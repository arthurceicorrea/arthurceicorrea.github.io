# Plano de reformulação do site

> **Encerrado em 02/12/2026.** Este plano ficou como histórico: as Etapas 0 a 15 foram feitas. As 16 a 20 passaram à etapa E do [roteiro](ROADMAP.md); o texto delas aqui continua a ser a especificação, salvo a 19, que será reescrita antes de ser feita, e a 20, bloqueada até Arthur decidir o posicionamento. O trabalho novo entra pelo roteiro ([ADR 13](adr/0013-an-open-roadmap-instead-of-a-finite-plan.md)).

Reorganizar o site, hoje concentrado num `index.html` de cerca de 1.400 linhas com quatro edições do mesmo conteúdo, em arquivos separados por função, com boas práticas. O visitante não deve notar diferença: mesmo visual, mesmo conteúdo, mesmas notas no Lighthouse.

Cada etapa é um ramo e um pull request. Uma etapa só começa depois que a anterior foi incorporada ao `main`.

## Regras que valem em todas as etapas

- **Visual e conteúdo idênticos**, salvo onde a etapa disser o contrário. Em qualquer mudança que possa alterar o visual, anexar capturas antes e depois, em 390 px e 1440 px, das páginas `/pt/` e `/en/`.
- **Os testes atuais são a rede de segurança.** Só se ajusta um teste quando a etapa muda de propósito o que ele verifica, e o pull request explica cada ajuste.
- **Nada de terceiros:** fontes, scripts, imagens e serviços vêm do próprio site. Nenhum rastreador.
- **Política de segurança de conteúdo restritiva.** Nunca `'unsafe-inline'` nem `'unsafe-eval'`.
- **Acessibilidade WCAG 2.2 AA**, verificada pelo axe e pelo Lighthouse (acessibilidade ≥ 95).
- **Nenhum framework rodando no navegador.** Ferramentas de build e de teste podem ser usadas.
- **Sem telefone, endereço ou dados de saúde** em páginas e currículos.
- **Interface e apresentação, nos quatro idiomas:** mudou um texto num idioma, mude nos quatro. **Artigos, só em inglês** (a partir da Etapa 12): o texto e o título ficam em inglês, e o resumo de cada artigo, que é apresentação, nos quatro idiomas.
- **O relatório final de cada etapa** explica, em português simples, o que mudou e por quê.

## Estrutura de destino

```
src/
  page.html          modelo da página (Jinja2), escrito uma vez
  404.html           modelo da página de erro
  content/
    pt.toml          textos de cada idioma
    en.toml
    es.toml
    it.toml
  css/
    tokens.css       cores, fontes, medidas
    base.css         tipografia e elementos
    layout.css       topo, sumário, seções
    components.css   ficha, projetos, botões
  js/
    language.js      escolha do idioma (roda cedo, no <head>)
    page.js          copiar e-mail, voltar ao topo, seção atual, impressão
static/              fontes, currículos, imagens, vCard, robots.txt
ci/                  build e ferramentas do pipeline
tests/               testes em pytest
docs/
  PLAN.md            este arquivo
  adr/               registros de decisão
```

A estrutura é o destino. Cada etapa chega a uma parte dela.

---

## Etapa 0: preparação

**Objetivo:** deixar o repositório pronto para as próximas etapas, sem mudar o site.

**O que muda**
- `CLAUDE.md` na raiz e este `docs/PLAN.md`.
- `LICENSE` com a licença MIT para o código. No README, uma nota dizendo que textos, currículos e imagens são de Arthur Cei Corrêa, com todos os direitos reservados.
- `.editorconfig`: UTF-8, LF, indentação de 2 espaços, 4 em Python, linha final.
- `Makefile` com:
  - `make setup`: instala as dependências de `ci/requirements.txt` e `ci/package.json`;
  - `make build`: roda `python ci/build.py`;
  - `make test`: roda validação, teste no navegador e acessibilidade, na ordem do workflow;
  - `make serve`: roda `python -m http.server 8000 -d _site`.
- README: seção "Como rodar localmente" usando o `make`.

**Fora do escopo:** qualquer mudança em `index.html`, CSS, JS ou testes.

**Pronto quando:** `make build && make test` passa, o `_site/` gerado é idêntico byte a byte ao de antes (exceto `version.txt` e a data do rodapé), e o pipeline do pull request está verde.

**O que Arthur precisa entender:** para que serve cada arquivo novo e o que cada alvo do `make` executa.

---

## Etapa 1: fluxo por pull request (feita por Arthur no GitHub)

**Objetivo:** nada entra no `main` sem o pipeline verde.

Esta etapa é uma configuração, não código. Arthur faz no GitHub:

1. Settings → Rules → Rulesets → **Proteger main** → editar.
2. Marcar **Require a pull request before merging**, com 0 aprovações obrigatórias, porque o projeto tem uma pessoa só.
3. Marcar **Require status checks to pass** e adicionar a verificação **Validar**.
4. Manter **Restrict deletions** e **Block force pushes**. Não adicionar ninguém à lista de exceções.
5. Salvar e confirmar com a passkey.

**Pronto quando:** um pull request de teste mostra a verificação **Validar** como obrigatória, e um push direto no `main` é recusado.

**O que Arthur precisa entender:** a diferença entre proteger o deploy (o que já existia) e proteger o próprio `main`.

---

## Etapa 2: CSS e JavaScript em arquivos próprios

**Objetivo:** tirar o `<style>` e o `<script>` embutidos de `index.html` e `404.html`.

**O que muda**
- O CSS vai para `src/css/` (tokens, base, layout, components) organizado com `@layer`. O build junta tudo num único `/assets/site.css`.
- O JavaScript vai para `src/js/`:
  - `language.js` decide o idioma. Continua carregado no `<head>` sem `defer`, porque precisa agir antes da primeira pintura da página, para o visitante não ver o idioma errado piscar.
  - `page.js` cuida do resto e é carregado como módulo (`type="module"`).
- A política de segurança passa a ser `style-src 'self'; script-src 'self'`, sem hashes. O bloco JSON-LD (`application/ld+json`) continua embutido, porque é dado e não código executado.
- Sai `ci/csp_hash.py`. Em `ci/validate.py`, a verificação de hashes vira outra: nenhum `<style>` ou `<script>` embutido além do JSON-LD, nenhum atributo `style=` ou `on...=`, e a política exatamente como definida.

**Fora do escopo:** modelo, textos por idioma, a raiz.

**Pronto quando:**
- as capturas antes e depois são idênticas pixel a pixel, conferidas com um script de comparação do Playwright, nas quatro páginas de idioma e na raiz, em 390 px e 1440 px;
- todos os testes passam;
- o Lighthouse mantém as notas.

**O que Arthur precisa entender:** por que `'self'` é tão seguro quanto os hashes aqui, e por que `language.js` não pode ser adiado.

---

## Etapa 3: modelo único e textos por idioma

**Objetivo:** acabar com as quatro cópias da página.

**O que muda**
- `src/page.html`, um modelo Jinja2 com a estrutura da página escrita uma vez, e `src/404.html`.
- `src/content/{pt,en,es,it}.toml` com todos os textos. Os projetos ficam como uma lista de dados: acrescentar um projeto é acrescentar um bloco.
- `ci/build.py` passa a montar cada página a partir do modelo e do arquivo do idioma, em vez de recortar edições de um HTML grande. Gera título, descrição, Open Graph, `canonical`, `hreflang`, sitemap e `version.txt`, como hoje.
- **A raiz muda de propósito.** Deixa de carregar os quatro idiomas e passa a ser a edição em inglês (`x-default`). O `language.js`, na raiz, leva o visitante para `/pt/`, `/es/` ou `/it/` pela mesma ordem de hoje: `?lang=`, depois o fuso do aparelho, depois o idioma do navegador. Sem JavaScript, a raiz fica em inglês.
- Os arquivos estáticos (fontes, currículos, imagens, vCard, robots) vão para `static/`, copiados como estão.
- Novo teste: cada chave presente em `pt.toml` existe nos outros três. Faltou um texto, o build falha.
- Jinja2 entra em `ci/requirements.txt`, com versão exata.

**Fora do escopo:** mudar textos. Esta etapa move conteúdo, não o reescreve.

**Pronto quando:**
- `/pt/`, `/en/`, `/es/` e `/it/` ficam iguais pixel a pixel às de antes;
- a raiz redireciona conforme o descrito;
- os testes de idioma do `ci/smoke.py`, e também os checks da raiz em `ci/validate.py` e `ci/monitor.py` (que exigiam as quatro edições na raiz), foram ajustados só no que diz respeito à raiz, cada ajuste explicado no pull request;
- tudo mais passa sem mudança.

Se o pull request ficar grande demais para revisar, dividir em dois: primeiro as páginas de idioma, depois a raiz.

**O que Arthur precisa entender:** como um modelo e quatro arquivos de texto geram cinco páginas, e por que a raiz mudou.

---

## Etapa 4: testes em pytest

**Objetivo:** trocar os scripts com a função `check()` caseira pelo padrão de mercado.

**O que muda**
- `tests/` com pytest: `test_static.py` (o que hoje está em `validate.py`), `test_browser.py` (`smoke.py`), `test_a11y.py` (`a11y.py`). Mesmas verificações, uma por teste, com nomes descritivos.
- `make test` e o workflow passam a rodar `pytest`.
- pytest entra em `ci/requirements.txt`, com versão exata.

**Fora do escopo:** novas verificações, exceto se uma antiga não puder ser reproduzida igual.

**Pronto quando:** o número de verificações é igual ou maior que antes, e quebrar de propósito uma página (por exemplo, apagar um texto em `it.toml`) faz o teste certo falhar com uma mensagem clara.

**O que Arthur precisa entender:** como rodar um teste só (`pytest -k nome`) e como ler uma falha.

---

## Etapa 5: verificadores de estilo de código e cache no pipeline

**O que muda**
- Stylelint (configuração padrão) para `src/css/`, ESLint (recomendado) para `src/js/` e Prettier para CSS e JS, como dependências de desenvolvimento em `ci/package.json`, com versões exatas. Novo `make lint`, e um passo no workflow antes dos testes.
- Cache das dependências do pip e do npm no pipeline, com ações presas por hash de commit, como as demais.

**Fora do escopo:** mudar regras para silenciar erros. Erro real se corrige; regra que não se aplica ao projeto se desliga com um comentário explicando.

**Pronto quando:** `make lint` passa, e o tempo do job **Validar** antes e depois aparece no pull request.

---

## Etapa 6: documentação

**O que muda**
- README reescrito: o que é o site, como rodar, a estrutura de pastas, o pipeline (o que cada etapa verifica) e o monitoramento semanal.
- `docs/adr/` com um registro curto por decisão (contexto, decisão, consequências):
  1. GitHub Pages, publicado só pelo GitHub Actions
  2. Política de segurança em meta tag, com `'self'`
  3. Idioma pelo fuso horário, e não pelo endereço IP
  4. Nenhum recurso de terceiros e nenhum analytics
  5. Jinja2 e TOML em vez de um gerador de sites ou framework
  6. Um pull request por mudança, com o pipeline obrigatório
  7. Ações do GitHub presas por hash de commit

**Pronto quando:** Arthur leu cada registro e confirmou que descreve o que ele decidiu.

---

## Etapa 7: currículos gerados a partir do conteúdo

**Objetivo:** o site e os currículos nunca mais se desencontrarem.

**O que muda**
- `src/cv.html`, o modelo do currículo, e os dados que só o currículo usa nos arquivos de conteúdo.
- O build gera os quatro PDFs em A4 com o Playwright (`page.pdf`), no lugar dos PDFs feitos à mão.
- As verificações atuais de currículo continuam valendo: nenhum telefone, rodapé no idioma do currículo.

**Pronto quando:** os quatro PDFs são gerados no pipeline, o texto bate com o site, e Arthur aprovou o visual comparando com os PDFs atuais.

---

## Etapa 8: refinamento tipográfico

**Objetivo:** dar ao lema o lugar de única nota alta da página e tirar da interface os vícios de página gerada por máquina. É a única etapa da reformulação que muda o visual de propósito; o conteúdo continua o mesmo.

**O que muda**
- O lema vira inscrição: o Cinzel em tamanho grande, em duas linhas fixas, com o ponto romano (interpunct) entre as palavras da primeira, decorativo e silencioso para leitores de tela.
- O Cinzel fica só onde é inscrição: o lema, a atribuição e os títulos das seções. Menu, seletor de idioma, botões, "Ver detalhes", "Copiar" e o link de pular passam ao EB Garamond, em caixa normal; os idiomas em versaletes.
- O nome passa ao EB Garamond, em caixa normal e um pouco maior, como o autor sob a epígrafe. A animação própria do nome, que fechava o espaçamento das letras, sai: ele surge como o resto da apresentação.
- Saem os pontos médios do seletor de idioma e da linha dos ofícios, que passa a ser uma frase em itálico, com vírgulas.
- Cores, contrastes, textos, a página 404 e os currículos não mudam. No currículo o nome fica em Cinzel: lá não há lema com que disputar, e o nome é o único título da página.
- Um registro de decisão (ADR 9) explica a escolha.

**Pronto quando:** os testes e o `make lint` passam, o Lighthouse mantém as notas, a 404 fica igual pixel a pixel, e Arthur aprovou as capturas antes e depois das páginas de idioma e da raiz, em 390 px e 1440 px.

**O que Arthur precisa entender:** por que gastar a ousadia num lugar só, por que o ponto romano pertence ao lema e não ao menu, e por que o nome muda no site e não no currículo.

---

## Etapa 9: domínio próprio

Domínio: `arthurceicorrea.dev`, comprado na Cloudflare em 25/11/2026. A etapa sai em três pull requests, para que cada merge chegue ao `main` com o pipeline verde: a infraestrutura; depois de o domínio responder com certificado, o proxy; depois do proxy aplicado, a troca do endereço e a conferência dos cabeçalhos no ar.

**Feito por Arthur, antes do código**
- Compra do domínio e DNSSEC ligado.
- Um bucket R2, `arthurceicorrea-tfstate`, para o estado do Terraform.
- Duas credenciais de cada tipo, todas restritas a este domínio ou a este bucket: um token da Cloudflare e uma chave do R2 só de leitura, guardados como segredos do repositório para o `plan` do pipeline; um token e uma chave de escrita, só no gerenciador de senhas de Arthur, para o `apply`. Nunca num arquivo.

**Pull request A: infraestrutura** (o site não muda)
- `infra/` com Terraform (provedor da Cloudflare), versões exatas e estado no R2:
  - DNS apontando para o GitHub Pages, `www` e o registro TXT que verifica o domínio no GitHub;
  - registros que declaram que o domínio não tem e-mail (MX nulo, SPF e DMARC), contra e-mails falsos em nome dele;
  - redirecionamento do `www` e cabeçalhos de segurança: política de segurança com `frame-ancestors 'none'`, HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`;
  - SSL Full (strict), e desligado tudo o que reescreve o HTML ou injeta scripts.
- O proxy da Cloudflare começa desligado, porque o GitHub só emite o certificado quando o DNS aponta direto para ele.
- `terraform plan` roda no pull request (workflow `infra.yml`). `terraform apply` é feito por Arthur, conforme `infra/README.md`.
- Depois do `apply`, Arthur verifica o domínio no GitHub, informa-o em Settings → Pages, espera o certificado e marca "Enforce HTTPS". O arquivo `CNAME` não é preciso: com a publicação pelo GitHub Actions, o GitHub o ignora e usa essa configuração.
- Registro de decisão: ADR 10.

**Pull request B1: proxy**
- O proxy é ligado, e com ele os cabeçalhos e o redirecionamento. Antes do `apply`, o certificado Universal da Cloudflare precisa estar ativo.
- Fica separado da troca do endereço porque o merge publica o site e confere o que está no ar na hora: os cabeçalhos só existem depois do `apply`, que vem depois do merge.

**Pull request B2: troca do endereço**
- Troca do endereço do site em todo lugar: `ci/build.py`, `static/` (vCard, robots), sitemap, `canonical`, testes, workflows e README. O endereço antigo `arthurceicorrea.github.io` passa a redirecionar sozinho.
- O monitoramento passa a conferir também os cabeçalhos de segurança no ar.
- Fora do repositório, feito por Arthur: README do perfil e LinkedIn.

---

## Etapa 10: agradecimento (colofão e página Gratiarum actio)

**Objetivo:** incluir no site um agradecimento católico, tomista, no tom visual do site (fundo escuro, dourado, Cinzel e EB Garamond, lema "Sapientis est ordinare"). O texto agradece primeiro a Deus e depois à esposa de Arthur, nessa ordem, de propósito: é a ordem da caridade em Santo Tomás e ecoa o lema. A esposa não é nomeada: o texto diz sempre "minha esposa". Esta etapa muda o conteúdo e o visual de propósito, só no que se descreve abaixo.

**O que muda**
- **Colofão.** Primeira linha do rodapé, discreta, com a fórmula latina *Non nisi te, Domine*, na raiz e nas páginas de idioma. O lema continua no alto, como única nota alta da página (Etapa 8): a página abre com o lema e fecha com o colofão. O latim é o mesmo nos quatro idiomas e não se traduz.
  - É um link para a página Gratiarum actio no idioma atual. Na raiz, que é a edição em inglês, leva a `/en/gratiarum-actio/`.
  - Na própria página Gratiarum actio, o colofão aparece sem link.
  - A 404 não recebe colofão: não tem rodapé e mostra os quatro idiomas de uma vez.
- **Página Gratiarum actio**, em `/pt/gratiarum-actio/`, `/en/gratiarum-actio/`, `/es/gratiarum-actio/` e `/it/gratiarum-actio/`. O endereço é o mesmo nos quatro idiomas, porque é latim.
  - Modelo próprio em `src/` (por exemplo, `src/gratiarum.html`), com o mesmo `<head>`, a mesma política de segurança, as mesmas folhas de estilo e o mesmo rodapé da página principal.
  - A prosa e as traduções das citações vão numa tabela nova, `[gratiarum]`, em cada `src/content/{pt,en,es,it}.toml`. O latim fica escrito uma vez só, no modelo, como hoje o lema em `src/page.html`: assim é idêntico nos quatro idiomas por construção.
  - `ci/build.py` gera as quatro páginas, cada uma com título, descrição, Open Graph, `canonical` e `hreflang` próprios (o `x-default` aponta para a edição em inglês), e as acrescenta ao sitemap.
  - O seletor de idioma leva à mesma página nos outros idiomas, e há um link de volta à página inicial do idioma.
- **Latim marcado.** Todo trecho em latim, no colofão e na página, inclusive os que aparecem no meio da prosa, leva `lang="la"`, por acessibilidade.
- **Testes**
  - As quatro páginas novas entram em `PAGES`, em `tests/helpers.py` e em `ci/monitor.py`, e nas `url` de `ci/lighthouserc.json`, para que valham nelas as verificações que já existem: política de segurança, telefones, links, validador do W3C, axe e Lighthouse.
  - Novos testes: cada página com colofão o tem como link para a página Gratiarum actio do próprio idioma (na raiz, a do inglês); na página Gratiarum actio, o colofão não é link; todo trecho em latim tem `lang="la"`; os trechos em latim são idênticos nas quatro edições.
  - `tests/test_content.py` passa a cobrir a tabela `[gratiarum]` sem mudança: cada chave de `pt.toml` precisa existir nos outros três.

**Texto da página**

A versão em português está abaixo. As versões em inglês, espanhol e italiano são traduções fiéis dela, no mesmo registro elevado. O latim não muda: cada citação latina fica em latim nos quatro idiomas, seguida da tradução no idioma da página. Só a prosa e as traduções são traduzidas.

- Título: *Gratiarum actio*
- Epígrafe:
  > *Ingressum instruas, progressum dirigas, egressum compleas.*
  > Instruí o começo, dirigi o progresso, completai o fim.
  > — Santo Tomás de Aquino, oração *Creator ineffabilis*
- Parágrafo 1:
  > A Deus, ótimo e máximo, princípio e fim de todas as coisas, rendo graças em primeiro lugar, como é de justiça. Se é próprio do sábio ordenar, e se, como ensina Santo Tomás, o nome de sábio pertence propriamente àquele que considera o fim do universo, que é também o seu princípio (Suma contra os Gentios I, 1), então ordenar o meu trabalho é ordená-lo a Ele. Tudo o que aqui se mostra d'Ele procede, pois toda dádiva perfeita desce do Pai das luzes (Tg 1, 17).
- Parágrafo 2:
  > Depois, à minha esposa. "*Domus et divitiae dantur a parentibus; a Domino autem proprie uxor prudens*": a casa e as riquezas vêm dos pais, mas a esposa prudente vem propriamente do Senhor (Pr 19, 14). E entre marido e mulher, diz Santo Tomás, "*maxima amicitia esse videtur*", parece haver a maior das amizades (Suma contra os Gentios III, 123). Por ela, companheira dos trabalhos e consolo da vida, rendo graças a Deus, e a ela agradeço de todo o coração.
- Fecho, em latim e sem tradução: *Laus Deo.*

Dedicatória curta em latim, guardada para usos futuros (por exemplo, nos currículos). Não entra na página nesta etapa: a epígrafe já abre a página, a dedicatória repetiria os dois parágrafos, e ainda não tem tradução aprovada por Arthur.

> *Deo Optimo Maximo, principio et fini omnium, a quo omne datum optimum descendit, primas gratias ago; deinde uxori meae, praecipuo eius dono, laborum sociae et vitae solacio.*

**Fora do escopo:** mudanças de estrutura alheias à etapa; a dedicatória na página; a 404 e os currículos.

**Pronto quando:**
- o colofão está visível e funcional na raiz e nas quatro páginas de idioma, levando à página Gratiarum actio no idioma certo;
- a página existe nos quatro idiomas, com o latim idêntico em todos e marcado com `lang="la"`;
- o nome da esposa não aparece em parte alguma: textos, metadados, commits e pull request;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas, também nas páginas novas;
- o pull request traz capturas antes e depois, em 390 px e 1440 px, do rodapé de `/pt/` e `/en/`, e capturas da página nova nos mesmos tamanhos (ela não tem "antes");
- o relatório final explica cada mudança em português simples, como para uma entrevista.

**O que Arthur precisa entender:** como uma página nova entra no build (modelo, tabela de textos, endereços, sitemap) sem copiar a estrutura da página principal; por que o latim fica escrito uma vez só no modelo e a prosa nos arquivos de idioma; e para que serve `lang="la"`: leitores de tela e tradutores automáticos sabem que o trecho é latim e não o leem como se fosse português ou inglês.

---

## Etapas 11 a 13: privacidade e artigos

As três etapas seguintes vêm de uma discussão de 25 a 27/11/2026, registrada no ADR 11. Arthur passa a publicar artigos com regularidade: no site primeiro e, depois, no LinkedIn, com um resumo e o link. Os artigos são escritos só em inglês; o resto do site continua nos quatro idiomas. A privacidade vem antes porque é pequena, descreve uma situação que já existe (a Cloudflare está na frente do site desde a Etapa 9) e cria no build a peça que as listas de artigos vão usar: uma página nos quatro idiomas, com endereço traduzido, registrada numa tabela única de páginas.

---

## Etapa 11: aviso de privacidade

**Objetivo:** dizer com exatidão, numa página curta nos quatro idiomas, o que o site não faz e o que acontece fora dele; e garantir com testes que a página, o rodapé e o site nunca se contradigam.

**O que muda**
- **Página de privacidade** em `/pt/privacidade/`, `/en/privacy/`, `/es/privacidad/` e `/it/privacy/`. O endereço é traduzido, ao contrário da Gratiarum actio, que é latim.
  - Modelo próprio, `src/privacy.html`, que estende `src/layout.html`: mesmo `<head>`, mesma política de segurança, mesmo rodapé. No topo (bloco `top`), o link de volta à página inicial do idioma, como na Gratiarum actio.
  - Os textos e o endereço de cada idioma numa tabela nova, `[privacy]`, em cada `src/content/{pt,en,es,it}.toml`.
  - O seletor de idioma leva à mesma página nos outros idiomas.
- **Rodapé.** A frase "Página sem cookies, sem rastreadores e sem recursos de terceiros." passa a ser link para a página de privacidade do idioma, em todas as páginas com rodapé. O texto da frase não muda.
- **Tabela única das páginas** em `ci/build.py`. Cada entrada diz o modelo, o endereço em cada idioma (traduzido ou igual) e as versões alternativas; dela saem a montagem, o `canonical`, o `hreflang` (o `x-default` aponta para a edição em inglês) e o sitemap, que hoje são escritos caso a caso. A Gratiarum actio passa a usar a tabela, sem nenhuma mudança no que se publica.
- **Infraestrutura, só um comentário.** Em `infra/settings.tf`, junto ao bloco `cloudflare_bot_management`: ligar qualquer desses recursos faz a Cloudflare pôr cookies (por exemplo, `__cf_bm`) e obriga a mudar a página de privacidade e o rodapé. O `terraform plan` não muda.
- **Testes**
  - As quatro páginas entram em `PAGES` (`tests/helpers.py`), em `ci/monitor.py` e nas `url` de `ci/lighthouserc.json`, para que valham nelas as verificações que já existem.
  - Novo: toda página listada no `sitemap.xml` está em `PAGES`. Assim nenhuma página nova escapa dos testes, e a lista dos testes continua escrita à parte, sem concordar com o build por construção.
  - Novo: em toda página com rodapé, a frase de privacidade é link para a página de privacidade do próprio idioma.
  - Novo: as quatro edições da página de privacidade têm o link da política da Cloudflare, o da declaração do GitHub (os dois em `ALLOWED_EXTERNAL`) e o e-mail.
  - Novo: nenhum arquivo de `src/js/` usa `document.cookie`, `localStorage`, `sessionStorage`, `indexedDB`, `fetch`, `XMLHttpRequest` ou `sendBeacon`. É o que sustenta "nada guardado, nada enviado".
  - Novo, no navegador: depois de visitar as páginas, o navegador não tem cookie nenhum do site, e o `localStorage` está vazio.
  - Novo, no ar (`ci/monitor.py`, a cada publicação e toda semana): nenhuma resposta do site traz `Set-Cookie`. É o teste que percebe se alguém ligar o Bot Fight Mode no painel da Cloudflare, fora do Terraform.

**Texto da página**

A versão em português está abaixo. As versões em inglês, espanhol e italiano são traduções fiéis dela. Os links das duas políticas levam às páginas em inglês e dizem isso (`hreflang="en"` e a indicação "em inglês" no texto).

- Título: Privacidade
- Parágrafo 1:
  > Este site não usa cookies, não guarda nada no seu navegador, não mede visitas e não carrega nada de outros sites: fontes, estilos, scripts e imagens vêm dele mesmo. O idioma é escolhido no seu aparelho, pelo fuso horário, sem consultar serviço algum, e o endereço desta página não é enviado aos sites para onde os links levam.
- Parágrafo 2, com a lista:
  > Fora do site, dois serviços recebem a sua visita, como acontece com qualquer site publicado neles:
  > - a Cloudflare, que responde pelo domínio `arthurceicorrea.dev` e entrega as páginas, processa o seu endereço IP e dados da conexão (política de privacidade da Cloudflare, em inglês);
  > - o GitHub Pages, que hospeda o site, registra o endereço IP de quem visita, por segurança, e o recebe da Cloudflare a cada página buscada (declaração de privacidade do GitHub, em inglês).
- Parágrafo 3:
  > Nenhuma das duas políticas fixa um prazo de guarda desses registros. Ao seguir um link para o LinkedIn ou o GitHub, você passa às regras desses sites. Dúvidas: (o e-mail, como link).

Os fatos por trás do texto, conferidos em 27/11/2026:
- GitHub, [What is GitHub Pages?](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages), seção "Data collection": o endereço IP de quem visita é registrado e guardado por segurança, com ou sem login no GitHub. A [declaração de privacidade](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) não dá prazo de retenção.
- Cloudflare, [HTTP headers](https://developers.cloudflare.com/fundamentals/reference/http-headers/): `CF-Connecting-IP` e `X-Forwarded-For` são acrescentados por padrão e levam o IP do visitante ao servidor de origem. Por isso o GitHub recebe o IP mesmo com o proxy ligado; quem usa o endereço antigo em `github.io` fala direto com o GitHub antes do redirecionamento.
- Cloudflare, [política de privacidade](https://www.cloudflare.com/privacypolicy/): processa endereços IP e dados de roteamento dos visitantes, é processadora dos registros e encaminha os visitantes ao dono do site; não fixa prazo de retenção desses registros. Daí o e-mail de contato na página.
- Cloudflare, [cookies](https://developers.cloudflare.com/fundamentals/reference/policies-compliances/cloudflare-cookies/): os cookies que ela põe vêm de recursos que se ligam (Bot Management, Bot Fight Mode, regras de taxa, desafios); o Terraform os mantém desligados ([ADR 10](adr/0010-cloudflare-in-front-of-github-pages-managed-by-terraform.md)).

**Fora do escopo:** alegar conformidade com qualquer lei (a página só descreve fatos verificáveis); mudar o texto da frase do rodapé; mudar configurações da Cloudflare; os artigos.

**Pronto quando:**
- a página existe nos quatro idiomas, com o texto aprovado por Arthur;
- a frase do rodapé é link em todas as páginas com rodapé, e a Gratiarum actio é publicada igual a antes;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas, também na página nova;
- depois do merge, a conferência no ar passa, inclusive a de `Set-Cookie`;
- o pull request traz capturas antes e depois, em 390 px e 1440 px, do rodapé de `/pt/` e `/en/`, e capturas da página nova nos mesmos tamanhos.

**O que Arthur precisa entender:** por que a frase "sem cookies" depende de uma configuração da Cloudflare, e como a conferência no ar a garante; por que o GitHub recebe o IP do visitante mesmo com a Cloudflare na frente; por que a página descreve fatos e não alega conformidade com lei; e como a tabela única de páginas evita escrever endereços, `hreflang` e sitemap caso a caso.

---

## Etapa 12: artigos

**Objetivo:** publicar artigos no próprio site, em inglês, apresentados nos quatro idiomas. A estreia é um artigo de apresentação do site e do projeto; junto com ele, o ensaio que já está no LinkedIn passa a morar no site.

**Feito por Arthur, antes do código**
- Fornecer o texto final do artigo de apresentação, redigido na sessão de Comunicação, já atualizado com a etapa em que o projeto estiver (o rascunho é de 25/11/2026, quando o plano ia até a Etapa 8), o título e o resumo nos quatro idiomas.
- Fornecer o texto integral de "From Purism to Prudence: Artificial Intelligence and the Right Order of Means", publicado no LinkedIn em 24/08/2026.
- Confirmar o resumo do ensaio nos quatro idiomas (são os de `[article]`, hoje nos arquivos de conteúdo).

**O que muda**
- **Um arquivo por artigo**, `src/articles/<slug>.md`. O nome do arquivo é o slug: minúsculas sem acento, palavras separadas por hífen, curto. **Uma vez publicado, o slug nunca muda**; o título pode mudar. Os dois primeiros são o da apresentação, cujo slug sai do título final, e `src/articles/from-purism-to-prudence.md`.
  - Cabeçalho em TOML entre linhas `+++`, lido pelo `tomllib` (o exemplo é o do ensaio):
    ```toml
    +++
    title = "From Purism to Prudence: Artificial Intelligence and the Right Order of Means"
    date = 2026-08-24
    # updated = 2026-…   (opcional)
    linkedin = "https://www.linkedin.com/pulse/…"   # opcional: onde o texto também saiu

    [summary]
    en = "…"
    pt = "…"
    es = "…"
    it = "…"
    +++
    ```
  - Corpo em Markdown (CommonMark), escrito como prosa. Aspas e travessões tipográficos se escrevem diretamente, como nos arquivos TOML.
  - O build para, com uma mensagem que diz o arquivo e o campo, se faltar `title`, `date` ou um dos quatro resumos, se um resumo estiver vazio, se a data for inválida ou futura, ou se o nome do arquivo não seguir a regra do slug.
- **Markdown com `markdown-it-py==4.3.0` e `mdurl==0.1.2`**, versões exatas em `ci/requirements.txt`. Preset `commonmark`, com `html` desligado: todo HTML escrito no texto sai escapado, de modo que nenhum artigo introduz `<script>`, `style=` ou `on…=`, e a política de segurança e os testes continuam valendo sem exceção. Sem conversão tipográfica automática e sem notas de rodapé (se um texto precisar delas, entra `mdit-py-plugins`, com versão exata).
- **A língua de um trecho** (ajuste de 27/11/2026, durante a etapa). O site marca o latim com `lang="la"`, e a WCAG 3.1.2 (língua das partes, nível AA) pede que a língua de cada trecho se possa saber por programa; os dois primeiros artigos têm latim e grego no corpo. Entra `mdit-py-plugins==0.7.0`, só com o plugin `attrs`: `[Sapientis est ordinare]{lang=la}` vira `<span lang="la">…</span>`, também no título. O build aceita só o atributo `lang` e para diante de qualquer outro. Latim como `la`; grego transliterado como `grc-Latn`.
- **Código novo num módulo próprio**, `ci/articles.py`, importado por `ci/build.py`: lê e valida os artigos, transforma o Markdown e monta o feed. Os artigos, as listas e o feed entram na tabela única de páginas da Etapa 11.
- **Página de cada artigo**, só em inglês, em `/en/articles/<slug>/`, com o modelo `src/article.html`, que estende `src/layout.html`.
  - A página inteira é em inglês, inclusive o topo, o rodapé e as datas: `<html lang="en" data-lang="en">`. Com o idioma fixo, o script de idioma não leva ninguém a outra página, qualquer que seja o fuso.
  - Título, data e, quando houver `linkedin`, a linha "Originally published on LinkedIn on {date}", com o link.
  - `canonical` para a própria página e **nenhum `hreflang`**: não há versão em outra língua. O seletor de idioma marca EN como atual, e PT, ES e IT levam à lista de artigos naquela língua.
  - Dados estruturados: o mesmo nó `Person` da página inicial (mesmo `@id`) e um nó `Article` com `headline`, `description` (o resumo em inglês), `url`, `inLanguage` (`en`), `datePublished`, `dateModified`, `author` e, quando houver, `sameAs` com o endereço do LinkedIn.
  - Prévia de compartilhamento: `og:type` `article`, `article:published_time`, `article:modified_time`, `og:locale` `en_US` e a imagem `og.png`. Imagem de prévia própria de cada artigo fica para depois.
  - Tipografia, conforme o [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md): o título do artigo e os intertítulos em EB Garamond, o título maior; o corpo em EB Garamond, com cerca de 65 a 70 caracteres por linha. O Cinzel fica nos títulos de seção, como o "Artigos" da lista. O detalhe se decide com as capturas.
- **Listas de artigos nos quatro idiomas**, em `/pt/artigos/`, `/en/articles/`, `/es/articulos/` e `/it/articoli/`, com o modelo `src/articles.html`.
  - A interface (título, datas por extenso, rótulos) no idioma da lista. Os mesmos artigos nas quatro, do mais recente ao mais antigo, sem paginação.
  - Cada item: o título em inglês, com `lang="en"` no título e `hreflang="en"` no link; a data no formato do idioma; o resumo no idioma da lista.
  - No alto das listas em português, espanhol e italiano, uma frase: "Os artigos são escritos em inglês." (e o equivalente). Na inglesa, não.
  - As quatro declaram as versões nos outros idiomas (`hreflang`), e o seletor leva à mesma lista nos outros idiomas.
  - Um link para o feed.
- **Feed Atom único**, `/feed.xml`, com `xml:lang="en"`: resumo e texto completo de cada artigo, autor e datas. O identificador do feed e de cada entrada é um URI `tag:` (RFC 4151), que não depende do endereço do site: `tag:arthurceicorrea.dev,2026-11-25:articles` para o feed e `tag:arthurceicorrea.dev,2026-11-25:<slug>` para cada entrada (a data é a da compra do domínio, quando ele já era de Arthur). Um `<link rel="alternate" type="application/atom+xml">` em `src/layout.html` anuncia o feed em todas as páginas que usam a moldura.
- **Sitemap**: as quatro listas, com as versões por idioma, e cada artigo, sem versões alternativas; todos com `lastmod`.
- **Links no corpo dos artigos**: só `https`, abrindo na mesma aba (sem `target`), e nada carregado como recurso. `ALLOWED_EXTERNAL` continua valendo para os links da interface e dos modelos. Imagens dentro de artigos ficam fora desta etapa.
- **A estreia: o artigo de apresentação.** O texto é de Arthur, e a data é a do dia em que for publicado. Não tem campo `linkedin`, porque sai primeiro no site; o post no LinkedIn vem depois, com o resumo e o link. Como é o mais recente, aparece no topo das listas e do feed.
- **O ensaio do LinkedIn passa a ser um arquivo de artigo**, com a data original, 24/08/2026. Por ser mais antigo, vem depois da apresentação nas listas e no feed. Ajuste de 27/11/2026: Arthur tirou o ensaio do LinkedIn, então ele vai sem o campo `linkedin` e sem a linha "Originally published on LinkedIn"; o campo continua aceito, para um texto que também esteja lá.
- **Os dados saem do build e dos arquivos de idioma.** A constante `ARTICLE` de `ci/build.py` e as chaves `summary` de `[article]` saem; a seção da página inicial, o bloco `work` dos dados estruturados e o currículo passam a ler os arquivos de artigo.
  - A seção da página inicial mantém a forma atual nesta etapa, com um artigo só, o mais recente (a apresentação). O link leva à página do artigo no site, e os rótulos que citam o LinkedIn passam a citar o site. A forma nova da seção vem na Etapa 13.
  - O currículo continua com o ensaio, lido agora do arquivo dele. A escolha dos artigos do currículo vem na Etapa 13.
- **Registro de decisão:** [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md). O ADR 5 passa a dizer que foi estendido por ele.
- **Testes**
  - Do conteúdo, sem o site montado: o cabeçalho de cada artigo tem `title`, `date` e os quatro resumos, nenhum vazio; a data não está no futuro; o nome do arquivo segue a regra do slug.
  - **Endereços publicados não somem:** um arquivo `tests/published.txt` lista o endereço de cada artigo já publicado, e o teste falha se algum deles não existir no site montado. Acrescentar a linha faz parte de publicar um artigo.
  - Página do artigo: `lang="en"` e `data-lang="en"`; `canonical` para ela mesma e nenhum `hreflang`; dados estruturados com o artigo e a pessoa; o seletor leva às quatro listas.
  - Listas: o idioma da página e as quatro versões declaradas; cada título com `lang="en"`; a frase sobre o inglês nas três listas que não são inglesas; cada artigo de `src/articles/` aparece em cada lista, com o resumo do idioma.
  - Feed: XML bem formado, identificadores únicos e no formato `tag:`, cada link existe no site, datas coerentes com os cabeçalhos.
  - Links no corpo: só `https`, sem `target`, nada carregado como recurso.
  - No navegador: com o fuso do Brasil, a página do artigo continua em inglês; o seletor leva às listas; nenhum erro no console. O axe passa a cobrir uma lista e o artigo.
  - Ajustes em testes existentes, cada um explicado no pull request: "mesmas versões que a página inicial" passa a valer só para as páginas iniciais; `ALLOWED_EXTERNAL` deixa de valer para os links no corpo dos artigos; os testes do currículo e dos dados estruturados passam a ler o resumo do arquivo do artigo; as listas e o artigo entram em `PAGES`, em `ci/monitor.py` e no Lighthouse.

**Fora do escopo:** traduções de artigos (se um dia houver, ganham endereço próprio e só então entram `hreflang` e `workTranslation`); imagens e notas de rodapé nos artigos; categorias, paginação e busca; imagem de prévia por artigo; a forma nova da seção da página inicial e a escolha dos artigos do currículo (Etapa 13); banco de dados e gerador de sites (descartados no ADR 11).

**Pronto quando:**
- o artigo de apresentação está publicado em `/en/articles/<slug>/`, com o texto fornecido por Arthur e a data da publicação, no topo das listas e do feed;
- o ensaio está publicado em `/en/articles/from-purism-to-prudence/`, com o texto fornecido por Arthur e a data de 24/08/2026 (sem a menção ao LinkedIn, de onde saiu);
- `tests/published.txt` lista os dois endereços;
- as quatro listas e o feed existem, e o sitemap os lista;
- os currículos continuam em duas páginas e com o resumo do ensaio no seu idioma;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas, também nas páginas novas;
- o pull request traz capturas da página do artigo e das listas `/pt/artigos/` e `/en/articles/`, em 390 px e 1440 px, e antes e depois da seção da página inicial.

**O que Arthur precisa entender:** como um arquivo Markdown vira página (cabeçalho, corpo, modelo, tabela de páginas); por que o HTML dentro do Markdown fica desligado; por que o slug nunca muda e como `tests/published.txt` guarda isso; por que o feed usa identificadores `tag:` e não endereços; por que a página do artigo não tem `hreflang` e o seletor leva às listas; e por que os artigos ficam no repositório, e não num banco de dados, nem num gerador de sites.

---

## Etapa 13: artigos na página inicial e no currículo

**Objetivo:** mostrar os artigos mais recentes na página inicial sem que a seção cresça a cada publicação, e levar ao currículo só os artigos que Arthur escolher.

**O que muda**
- **A seção "Artigo" passa a "Artigos"**, no título e no sumário, nos quatro idiomas. A âncora muda junto: `#artigos`, `#articles`, `#articulos`, `#articoli`. Um link antigo para `#artigo` leva ao topo da página, sem erro.
- **Até três artigos, um em destaque e dois em linha:**
  - o mais recente, em destaque: título em inglês (`lang="en"`), data no formato do idioma e resumo no idioma da página;
  - os dois anteriores, uma linha cada: título e data;
  - nas páginas em português, espanhol e italiano, a frase "Os artigos são escritos em inglês." acima dos itens;
  - no fim, o link "Todos os artigos", para a lista do idioma, presente mesmo com um artigo só.
- **Sem carrossel e sem movimento.** Tudo visível, sem JavaScript. Um carrossel foi considerado e descartado: dois dos três artigos ficariam escondidos; passar sozinho seria um segundo movimento na página, contra o [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md), que deixa o fio dourado sob o lema como único; e a WCAG 2.2.2 exigiria botão de pausa e parada com o foco e com o mouse.
- **Currículo: no máximo dois artigos, escolhidos por Arthur**, com `cv = true` no cabeçalho do artigo. Cada um entra com título, data e o resumo no idioma do currículo, e uma linha final dá o endereço da lista de artigos no idioma. O build para se houver mais de dois marcados. O ensaio começa marcado; o artigo de apresentação não, porque interessa a quem visita o site, e pouco a quem lê um currículo.
- **Testes**
  - A página inicial mostra no máximo três artigos, o mais recente em destaque com o resumo do idioma, os outros só com título e data, e o link para a lista do idioma; a frase sobre o inglês nas três línguas que não são inglesas.
  - O sumário continua levando a cinco seções visíveis.
  - O currículo traz o resumo de cada artigo marcado, no seu idioma; no máximo dois marcados; o teste de "no máximo duas páginas" continua valendo.

**Fora do escopo:** mudar as outras seções da página inicial; carrossel ou qualquer rotação automática; mudar o desenho do currículo além da seção de artigos.

**Pronto quando:**
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas;
- Arthur aprovou as capturas antes e depois da seção, em `/pt/` e `/en/`, em 390 px e 1440 px, e os quatro currículos.

**O que Arthur precisa entender:** por que um artigo em destaque e dois em linha, e não um carrossel; por que o currículo leva os artigos escolhidos, e não os mais recentes; e por que mudar a âncora é aceitável aqui, ao contrário do slug de um artigo.

---

## Etapa 14: leitura dos artigos

**Objetivo:** que a página de um artigo seja agradável de ler, tenha a fisionomia do site e não ofereça um seletor de idioma que leva para fora dela. Vem de uma conversa de 27/11/2026, depois do merge da Etapa 13: na página do artigo, o seletor levava às listas, como se traduzisse algo; o topo só voltava à lista, e não à página inicial; e a leitura parecia a de um Markdown sem identidade.

**Decidido por Arthur, antes do código**
- O negrito é o EB Garamond semibold (600): um arquivo novo da mesma família e da mesma licença (OFL), servido pelo próprio site e baixado só nas páginas que usam negrito. Hoje o navegador engrossa a letra por conta própria. A alternativa, destacar pela cor, no dourado claro, foi descartada.

**O que muda**
- **Navegação da página do artigo.**
  - O seletor de idioma sai: nada se traduz ali, e ele levava o leitor para fora do artigo.
  - No topo, uma trilha, "Home / Articles". Home leva à raiz, onde o script de idioma escolhe a página inicial do visitante; Articles leva à lista em inglês. A trilha é um `<nav>` com nome acessível e separador só visual, e os dados estruturados ganham um `BreadcrumbList`.
  - No fim do artigo, links para as listas nas outras línguas, cada um escrito na própria língua e marcado com ela: *Resumos em português*, *Resúmenes en español*, *Riassunti in italiano*.
- **Listas de artigos.** No topo, a mesma trilha, no idioma da lista ("Página inicial / Artigos"), com "Artigos" marcado como a página atual. O seletor fica, porque as listas existem nos quatro idiomas.
- **Identidade da página do artigo**, só com elementos que o site já tem:
  - **Frontispício.** Acima do título, "Article" em Cinzel pequeno, como os títulos de seção; o título em EB Garamond, à direita; embaixo dele, o filete dourado do lema; sob o filete, a data e o tempo de leitura, calculado no build pelo número de palavras (por exemplo, "9 min read").
  - **Epígrafe.** Uma citação que abra o texto é composta como a epígrafe da *Gratiarum actio*: à direita, em itálico, com o filete embaixo.
  - **Capitular.** A primeira letra do texto, uma inicial em Cinzel dourado, de três linhas: letra de inscrição, conforme o [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md), que ganha essa linha.
  - **Intertítulos.** Em tela larga, pendem na margem esquerda, alinhados à direita, com o filete curto acima, como os títulos de seção da página inicial, mas em EB Garamond; no celular, sobre o texto.
  - **Corpo.** Letra um pouco maior e entrelinha mais folgada, mantendo de 65 a 70 caracteres por linha.
  - **Fecho.** O filete dourado à direita, seguido dos links para as listas.
  - **Negrito** em EB Garamond semibold.
- **Registros de decisão:** o [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md) passa a dizer que o artigo não tem seletor de idioma, e sim a trilha e os links finais; o ADR 9 ganha a capitular.
- **Testes**
  - Página do artigo: não há seletor; a trilha leva a `/` e a `/en/articles/`; os links finais levam às três listas, cada um com o `lang` da própria língua; `BreadcrumbList` nos dados estruturados; o tempo de leitura bate com a contagem de palavras.
  - Listas: a trilha no idioma da lista, com a página atual marcada.
  - A nova fonte existe e está declarada na folha de estilo; o monitoramento a confere no ar.
  - No navegador: o caminho artigo → Home cai na página inicial do idioma do visitante (com o fuso do Brasil, `/pt/`); nenhum erro no console; nenhuma rolagem horizontal com a capitular e os intertítulos na margem.
  - Ajustes, explicados no pull request: os testes do seletor na página do artigo passam a exigir a ausência dele; os do link de volta passam a conferir a trilha.

**Fora do escopo:** imagens nos artigos e imagem de prévia por artigo; índice do artigo; artigo anterior e próximo; mudar as outras páginas além do topo das listas.

**Pronto quando:**
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas;
- Arthur aprovou as capturas antes e depois dos dois artigos e das listas `/pt/artigos/` e `/en/articles/`, em 390 px e 1440 px.

**O que Arthur precisa entender:** por que o seletor sai do artigo e fica nas listas; o que é uma trilha e por que "Home" leva à raiz, e não a `/en/`; por que a capitular cabe no ADR 9; e como o build calcula o tempo de leitura.

---

## Etapa 15: alertas do CodeQL e política de segurança

**Objetivo:** resolver os quatro alertas que o CodeQL abriu no `main` e publicar a política de segurança do repositório, que o GitHub mostra como desligada. O visitante não nota diferença. Decidida em 27/11/2026, adiada por Arthur no mesmo dia e devolvida ao plano em 30/11/2026, quando a aba de segurança do GitHub mostrava quatro alertas do CodeQL e a política de segurança desligada.

**Os alertas, examinados um a um em 27/11/2026 e reconferidos em 30/11/2026**

| # | Alerta do CodeQL | Onde | Decisão |
|---|---|---|---|
| 1 | Use of insecure SSL/TLS version (alto) | `ci/monitor.py`, conferência do certificado | Corrigir: a versão mínima de TLS passa a ser explícita. |
| 3 | Client-side URL redirect (médio) | `src/js/language.js`, redirecionamento da página inicial | Não há falha explorável: o idioma só pode ser `pt`, `en`, `es` ou `it`, e a âncora vem depois da barra, então não muda o domínio nem o caminho. O código fica como está; Arthur dispensa o alerta como *False positive* (decidido em 30/11/2026; ver "Revisão de 30/11/2026"). |
| 4 | DOM text reinterpreted as HTML (alto) | a mesma linha | O mesmo do #3. |
| 2 | Bad HTML filtering regexp (alto, marcado como teste) | `tests/test_static.py`, teste de scripts embutidos | Não há falha: a expressão procura `<script>` no HTML que o próprio build gera e não filtra conteúdo de ninguém. O código fica como está; Arthur dispensa o alerta. |

**Feito por Arthur, no GitHub**
- Dispensar o alerta #2 como *Used in tests*, com o comentário: "Test code: the regex looks for inline scripts in the site's own build output; it does not filter untrusted input."
- Dispensar os alertas #3 e #4 como *False positive*, com o comentário: "The language comes from a closed list (pt, es, it) and the hash is appended after the path, so it cannot change the host or the path, and it is never written as HTML. Covered by tests/test_browser.py::test_home_redirect_keeps_the_anchor and test_home_redirect_ignores_hostile_anchors."
- Depois do merge, conferir em Security and quality que a análise do `main` fechou o alerta #1, que o #3 e o #4 constam como dispensados e que a política de segurança aparece como ativa.

**O que muda**
- **`ci/monitor.py`:** uma função só cria o contexto TLS do monitor, com `minimum_version = ssl.TLSVersion.TLSv1_2`, e as três conexões HTTPS passam a usá-la (as páginas lidas com `urlopen`, os redirecionamentos e o certificado). Nas versões atuais do Python o mínimo já é TLS 1.2, mas implícito; fica escrito, igual ao que a Cloudflare impõe (`min_tls_version = "1.2"` em `infra/settings.tf`).
- **`src/js/language.js`:** nenhuma mudança. A reescrita prevista foi tentada e desfeita (ver "Revisão de 30/11/2026").
- **`SECURITY.md`**, na raiz, em inglês como o README:
  - o que cobre: o site em `arthurceicorrea.dev`, o código, os workflows e a infraestrutura deste repositório;
  - como relatar: só pelo relato privado de vulnerabilidades do GitHub (link para `/security/advisories/new`), nunca numa issue pública; nenhum e-mail, porque o domínio não tem e-mail;
  - versão coberta: só a que está no ar, publicada do `main`;
  - o que fica de fora: falhas do próprio GitHub, do GitHub Pages ou da Cloudflare, que se relatam a eles;
  - nenhum prazo de resposta, porque Arthur não definiu um.
- **README:** o `SECURITY.md` entra na estrutura de pastas e ganha uma linha junto dos itens de segurança, em "What the site does".
- **Testes:** um teste novo no navegador, com o fuso do Brasil: a página inicial com `#projetos` leva a `/pt/#projetos`, e sem âncora leva a `/pt/`, sem `#` no fim. Ele guarda o comportamento do redirecionamento contra mudanças futuras. Um segundo teste tenta âncoras hostis (`#//evil.example/`, `#javascript:alert(1)` e `#"><img src=x onerror=alert(1)>`) e exige que o visitante fique no próprio site, em `/pt/`, sem diálogo, sem erro no console e sem elemento injetado: é a prova da dispensa do #3 e do #4.

**Fora do escopo:** mudar configurações do GitHub (análise de código, relato privado, regras do ramo); um workflow próprio do CodeQL no lugar da configuração padrão; comentários de supressão no código; qualquer outra mudança no monitor ou na escolha do idioma.

**Pronto quando:**
- a análise do CodeQL no pull request não aponta o alerta #1 nem alerta novo no código alterado; o #3 e o #4 ficam para a dispensa de Arthur;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o monitor passa contra o site no ar (na sessão, se ela alcançar o site; senão, no pipeline depois do merge);
- o pull request diz que não há mudança visual e, por isso, não traz capturas.

**Revisão de 30/11/2026, no pull request da etapa (#30).** A reescrita prevista para o #3 e o #4, com o `#` escrito no código, não bastou: a análise do pull request apontou as mesmas duas regras na nova linha, porque o texto da âncora, lido da URL, continua chegando a `location.replace`. A outra reescrita possível, comparar a âncora com uma lista fixa das seções, mudaria o comportamento (uma âncora fora da lista se perderia) e criaria uma lista a manter, só para satisfazer a ferramenta, sem certeza de que a satisfaria. Arthur decidiu: a linha original volta, o teste do redirecionamento fica, e o #3 e o #4 são dispensados como *False positive*, com a justificativa acima. Desfazer a reescrita evita que o `main` registre como corrigidos alertas que não foram corrigidos e abra outros na linha nova.

**O que Arthur precisa entender:** como o CodeQL segue um dado de uma "fonte" (a URL) até um "destino" (`location.replace`) e por que ele não enxerga as garantias do caminho, como a lista fechada de idiomas; quando se corrige o código e quando se dispensa um alerta, e por que dispensar exige justificativa; para que servem o `SECURITY.md` e o relato privado (divulgação coordenada: a falha chega primeiro ao dono, e não ao público); e por que escrever o TLS mínimo, mesmo quando ele já é o padrão.

---

## Etapas 16 a 18: ajustes depois da reformulação

> Desde 02/12/2026, estas três etapas estão na etapa E do [roteiro](ROADMAP.md#e-the-previous-plan-and-the-aesthetics) e são feitas por ele, com o texto abaixo. A 16 decide junto duas configurações da Cloudflare (o cache no navegador e o Network Error Logging).

As três etapas seguintes saem da lista "Depois da reformulação", no fim deste plano, e foram decididas por Arthur em 30/11/2026: uma etapa por item, nesta ordem de importância. A primeira corrige uma frase que hoje não diz toda a verdade; a segunda dá ao currículo um endereço curto, para cartões, e-mails e conversas; a terceira diz, antes do clique, o formato e o tamanho do que se vai baixar. "Competências ligadas às provas" continua na lista, adiada.

Os fatos abaixo foram conferidos no `main` em 30/11/2026 (commit `d930424`).

---

## Etapa 16: texto da página de privacidade

**Objetivo:** a página de privacidade dizer com exatidão como o idioma é escolhido, nos quatro idiomas, sem alongar o parágrafo além do necessário; e um teste impedir que o texto volte a omitir um critério.

**O problema.** O primeiro parágrafo (`[privacy].intro` em `src/content/{pt,en,es,it}.toml`) diz: "O idioma é escolhido no seu aparelho, pelo fuso horário, sem consultar serviço algum". Mas `src/js/language.js` segue esta ordem: o idioma fixo da página (`data-lang`, nas páginas de cada idioma), o parâmetro `?lang=` da URL, o fuso horário, o idioma do navegador e, por fim, inglês. O README e o [ADR 3](adr/0003-language-by-time-zone-not-ip-address.md) já descrevem a ordem certa; só a página de privacidade a encurta. Anotado na Etapa 12.

**O que muda**
- **Texto**, no campo `intro` de `[privacy]`, nos quatro idiomas. A frase sobre o idioma vira uma frase própria, e o resto do parágrafo não muda. Proposta em português, a aprovar por Arthur no pull request; as outras três são traduções fiéis:
  > O idioma é escolhido no seu aparelho, sem consultar serviço algum: pelo endereço, se ele o indicar; senão, pelo fuso horário ou, se este não bastar, pelo idioma do navegador; em último caso, inglês. O endereço desta página não é enviado aos sites para onde os links levam.

  "Pelo endereço" cobre os dois casos em que a URL decide: as pastas `/pt/`, `/en/`, `/es/` e `/it/`, que o build marca com `data-lang`, e o parâmetro `?lang=`.
- **Teste novo**, em `tests/test_content.py`, sem navegador:
  - lê em `src/js/language.js` a cadeia que escolhe o idioma, atribuída a `current` e escrita em várias linhas (`pick(root.getAttribute("data-lang")) || fromUrl() || fromZone() || fromBrowser() || "en"`), e tira dela a lista de critérios, sem depender das quebras de linha;
  - uma tabela no próprio teste liga cada critério da cadeia ao termo que o nomeia. São cinco critérios e quatro termos, porque `data-lang` e `fromUrl()` são os dois casos do endereço: `data-lang` e `fromUrl()`, endereço; `fromZone()`, fuso horário; `fromBrowser()`, idioma do navegador; `"en"`, inglês. Nos outros idiomas: *address*, *time zone*, *browser language*, *English*; *dirección*, *zona horaria*, *idioma del navegador*, *inglés*; *indirizzo*, *fuso orario*, *lingua del browser*, *inglese*. A comparação não distingue maiúsculas;
  - procura, no `intro` de cada idioma, a frase sobre o idioma (a que começa por "O idioma", "The language", "El idioma" ou "La lingua") e exige nela o termo de cada critério. No texto novo, procurar só nessa frase evita que o "endereço" da frase seguinte faça o teste passar por engano. No texto atual, o endereço desta página está na mesma frase que o idioma; por isso, contra o `main`, o critério do endereço passa por acaso, e o teste falha pelos outros dois que faltam (o idioma do navegador e o inglês);
  - se a cadeia ganhar um critério que a tabela não conhece, o teste falha dizendo qual: quem mudar o script é obrigado a mudar também o texto e o teste.

  Os termos ficam escritos no teste, e não lidos dos arquivos de texto, para que o teste não concorde com o texto por construção.

**Fora do escopo:** mudar `language.js` ou a ordem dos critérios; mudar os outros parágrafos da página, a frase do rodapé ou o README.

**Pronto quando:**
- o texto está nos quatro idiomas, aprovado por Arthur;
- o teste novo falha com o texto atual do `main`, nos quatro idiomas, por faltarem o idioma do navegador e o inglês (conferido na sessão e dito no pull request), e passa com o texto novo;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request;
- como o parágrafo cresce, o pull request traz capturas antes e depois de `/pt/privacidade/` e `/en/privacy/`, em 390 px e 1440 px.

**O que Arthur precisa entender:** por que um texto sobre privacidade precisa ser exato, e não só simpático (quem lê "só pelo fuso" pode concluir que o navegador não é consultado); por que o teste tira a lista de critérios do próprio código, e os termos de uma tabela escrita à parte; por que dois critérios do código (`data-lang` e `?lang=`) se dizem com uma só palavra, "endereço"; e por que a frase sobre o idioma virou uma frase separada, que o teste consegue isolar.

**Revisão de 30/11/2026, antes de abrir a etapa.** Reconferido no `main` (commit `7b98a02`): `language.js` e os quatro `intro` não mudaram desde o `d930424`. Duas imprecisões deste texto foram corrigidas acima. A cadeia citada omitia o primeiro critério, o `data-lang`, que o parágrafo "O problema" já nomeava, e aparecia numa linha só, quando o código a escreve em seis. E a tabela não dizia como cinco critérios cabem em quatro termos. Ficou também dito por que o teste falha hoje: falha pelo idioma do navegador e pelo inglês, não pelo endereço.

---

## Etapa 17: atalho `/cv`

**Objetivo:** um endereço curto, `arthurceicorrea.dev/cv`, que abre o currículo em PDF no idioma do visitante, pelo mesmo critério do resto do site, e que funciona também sem JavaScript.

**Como, e o que foi descartado**
- O GitHub Pages não redireciona no servidor. O caminho é uma página estática em `/cv/index.html`, na pasta onde já estão os PDFs. O `/cv` sem barra o próprio GitHub Pages leva a `/cv/`, como faz com qualquer pasta.
- Uma regra de redirecionamento na Cloudflare foi descartada: ela só poderia escolher pelo cabeçalho `Accept-Language`, isto é, pelo idioma do navegador, e não pelo fuso, o que contraria o critério do site ([ADR 3](adr/0003-language-by-time-zone-not-ip-address.md)). E poria lógica do site fora do repositório.

**O que muda**
- **Modelo novo**, `src/cv-shortcut.html`, montado por `ci/build.py` em `_site/cv/index.html`:
  - o mesmo `<head>` de segurança das outras páginas: a mesma política de segurança, `<meta name="referrer" content="no-referrer">` e nenhum script ou estilo embutido;
  - `<meta name="robots" content="noindex">`: o atalho não é uma página a indexar, e os buscadores já encontram os PDFs pelas páginas do site;
  - `<html lang="en" data-cv>`, sem `data-lang`, para que valha a escolha automática do idioma;
  - sem JavaScript, mostra os quatro links para os PDFs, cada um no seu idioma, com `lang` e `hreflang`, como a frase "Também em..." da página inicial;
  - o estilo é o da página 404 (`/assets/404.css`), se bastar; uma folha de estilo nova só se for preciso, e explicada no pull request.
- **`src/js/language.js`**, estendido sem mudar o que faz nas outras páginas:
  - com `data-cv` na raiz, depois de escolhido o idioma pela ordem de sempre (`?lang=`, fuso, navegador, inglês), leva o visitante ao PDF com `location.replace`, antes de o corpo ser lido, e o botão Voltar não cai num ciclo;
  - o destino sai de uma tabela com os quatro endereços escritos no código, indexada pelo idioma. Nenhum pedaço da URL (âncora, parâmetro ou caminho) é copiado para o destino. É a lição da Etapa 15: o CodeQL não enxerga a garantia da lista fechada, mas enxerga que o destino é um texto fixo;
  - a política de segurança continua sem `'unsafe-inline'`: o script é o mesmo arquivo `/assets/language.js`.
- **Fora do sitemap.** A página não entra na tabela de páginas que gera o sitemap, e o `robots.txt` não muda: um `Disallow` impediria o buscador de ler o `noindex`.
- **Testes**
  - Sem navegador: `/cv/index.html` existe, tem `noindex`, a política de segurança exata, nenhum script ou estilo embutido e os quatro links para PDFs que existem; não está no `sitemap.xml`. A página entra nas verificações gerais de páginas de `tests/test_static.py` que se aplicam a ela.
  - No navegador, com vários fusos (Brasil, Portugal, Itália, Espanha, México, EUA, Polônia com navegador em espanhol e Polônia com navegador em polonês) e com `?lang=it` vindo do Brasil: o navegador pede o PDF do idioma esperado. O teste confere o endereço pedido, e não a exibição, porque o Chrome sem interface pode baixar o PDF em vez de mostrá-lo.
  - No navegador, sem JavaScript: a página mostra os quatro links e não sai do lugar.
  - Nenhum erro no console e nenhum bloqueio da política de segurança.
  - Uma âncora ou um parâmetro hostil em `/cv/` não muda o destino: o visitante cai num dos quatro PDFs.
- **`ci/monitor.py`:** `/cv/` responde 200, em HTML, com a política de segurança e o `noindex`; `/cv` redireciona para `/cv/`.
- **README:** o atalho em "What the site does", junto ao item dos idiomas; o modelo novo na estrutura de pastas; e uma linha sobre os testes do atalho.

**Fora do escopo:** regras de redirecionamento na Cloudflare; mudar os nomes ou o conteúdo dos PDFs; pôr o `/cv` nos links da própria página (eles continuam apontando para o PDF de cada idioma); o Lighthouse no atalho, porque a página sai para um PDF assim que o script roda.

**Pronto quando:**
- `/cv` e `/cv/` abrem o PDF certo nos fusos testados, e a página sem JavaScript mostra os quatro links;
- a análise do CodeQL no pull request não aponta alerta novo. Se apontar, a etapa para e o caso vai a Arthur: nada de dispensar por conta própria;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas das outras páginas;
- depois do merge, a conferência no ar passa, inclusive a do `/cv`;
- o pull request traz capturas da página sem JavaScript, em 390 px e 1440 px, e diz que as outras páginas não mudam.

**O que Arthur precisa entender:** por que um site estático não redireciona no servidor e como uma página com script faz esse papel; por que a regra da Cloudflare foi descartada, embora fosse mais simples; por que o destino vem de uma tabela no código, e não da URL; e a diferença entre `noindex` e `Disallow` no `robots.txt`.

---

## Etapa 18: formato e tamanho nos links de download

**Objetivo:** dizer, em cada link de download, o formato e o tamanho do arquivo, por exemplo "PDF, 67 KB", nos quatro idiomas, com o separador decimal de cada um; o tamanho calculado no build, nunca escrito à mão.

**O problema do build.** Em `ci/build.py`, `main()` monta as páginas antes de imprimir os PDFs (`pages()` antes de `cvs()`). Quando os links são escritos, os PDFs ainda não existem e não há tamanho a medir. O vCard não tem esse problema: é um arquivo estático, copiado no começo.

**A escolha: reordenar o build, e não montar em duas passadas.** O `cvs()` só depende do conteúdo, dos artigos e da tabela de páginas, e não do HTML que `pages()` gera; nada impede que rode antes. Com a ordem nova, cópia dos estáticos, PDFs, páginas e sitemap, cada arquivo é medido depois de pronto e as páginas são montadas uma vez só. Montar em duas passadas (páginas com um tamanho provisório, depois os PDFs, depois as páginas de novo ou um remendo no HTML) faria o mesmo trabalho duas vezes e deixaria um momento em que o site montado diz um tamanho falso; um remendo no HTML seria frágil. O tamanho de um PDF pode variar um pouco entre máquinas, com a versão do Chrome; por isso vale o do build que publica, e nunca um número copiado para o texto.

**O que muda**
- **`ci/build.py`**
  - `main()` chama `cvs()` antes de `pages()`;
  - uma função dá o rótulo de um arquivo publicado: lê o tamanho em `_site/` e escreve o formato e o tamanho no idioma pedido;
  - a regra: 1 KB = 1.024 bytes; a partir de 10 KB, número inteiro (o currículo, com cerca de 67 KB, fica "PDF, 67 KB"); abaixo de 10 KB, e em MB, uma casa decimal (o vCard, com 294 bytes, fica "vCard, 0,3 KB" em português e "vCard, 0.3 KB" em inglês). Arredondamento comum, para o número mais próximo;
  - se o arquivo não existir, o build para com uma mensagem clara, em vez de publicar um tamanho vazio.
- **Textos**, em `src/content/{pt,en,es,it}.toml`: o separador decimal de cada idioma numa chave própria (vírgula em português, espanhol e italiano; ponto em inglês). O "(PDF)" que hoje está escrito nos textos dos botões sai deles, porque o formato passa a vir do build junto com o tamanho.
- **`src/page.html`**, os cinco links:
  - o "Currículo" do sumário (linha 36): o rótulo é curto e fica no topo; o formato e o tamanho vão no trecho só para leitores de tela, que hoje diz "(PDF)", para não alargar o sumário em 390 px. Se Arthur preferir o tamanho visível também ali, decide pelas capturas;
  - o botão do currículo na apresentação (linha 59) e o da seção Currículo (linha 190): "Baixar currículo (PDF, 67 KB)";
  - a frase com os outros três idiomas (linha 194): cada link ganha o seu tamanho ("English (PDF, 66 KB)"), e o "(PDF)." do fim sai;
  - o vCard, na seção Contato (linha 183): "Salvar nos contatos (vCard, 0,3 KB)", visível.
- **Teste novo**, em `tests/test_static.py`: em cada página de idioma, para cada link de download, lê o número exibido, converte de volta para bytes pela unidade e pelo separador do idioma, e confere que o arquivo real em `_site/` tem esse tamanho, dentro da margem do arredondamento. A conversão é escrita no teste, e não importada do build, para que os dois não concordem por construção. Confere também o formato ("PDF" ou "vCard") e que nenhum link de download ficou sem tamanho.

**Fora do escopo:** tamanho em links para fora do site ou nas páginas de artigos; mudar os PDFs; o atalho `/cv/` da Etapa 17 (se ela já estiver no ar, os quatro links dela ganham o tamanho pela mesma função, e o pull request diz isso).

**Pronto quando:**
- os cinco links mostram formato e tamanho nos quatro idiomas, com o separador certo;
- o teste novo passa, e falha se o tamanho for escrito à mão ou se o build medir o arquivo antes de ele existir;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas;
- o pull request traz capturas antes e depois das seções Apresentação, Contato e Currículo, e do sumário, em `/pt/` e `/en/`, em 390 px e 1440 px.

**O que Arthur precisa entender:** por que informar o tamanho antes do download (quem está no celular, com dados limitados, decide antes de clicar, e quem usa leitor de tela sabe que o link baixa um arquivo, e não abre uma página); por que a ordem do build importa e por que reordenar é melhor que montar duas vezes; por que KB de 1.024 bytes e por que o separador decimal muda com o idioma; e por que o teste converte o número de volta, em vez de comparar com o resultado da mesma função.

---

## Etapas 19 e 20: posicionamento profissional

> Desde 02/12/2026, estas duas etapas estão na etapa E do [roteiro](ROADMAP.md#e-the-previous-plan-and-the-aesthetics). A 19 será reescrita antes de ser feita (prévias no estilo do [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md), e uma por artigo). A 20 está [bloqueada](ROADMAP.md#blocked-stage-20-the-positioning) até Arthur decidir o posicionamento.

Decididas por Arthur em 30/11/2026, numa sessão de Decisão, a partir de um relatório sobre o mercado de engenharia de software e IA de 2027 a 2036. O site passa a apresentar Arthur com um eixo: **DevSecOps à frente, segurança de aplicações como especialidade e IA aplicada como terceiro termo**, em vez de três áreas com o mesmo peso. As razões, em resumo:
- no nível de entrada, as empresas pedem prova;
- a prova profissional de Arthur é DevOps, com dezesseis meses na Vivo;
- as provas de segurança são o projeto Frio Solidário e este site, que já aplica práticas de DevSecOps que a página não nomeia;
- a IA aplicada aparece nas competências, mas ainda sem projeto que a mostre.

O lema da apresentação ("DevOps · IA aplicada · Segurança") também está desenhado nas quatro imagens de prévia (`static/og.png` e `static/og-{pt,es,it}.png`), feitas fora do repositório, sem registro de como. Se só o texto mudasse, as prévias no LinkedIn e no WhatsApp continuariam dizendo o lema antigo. Por isso são duas etapas, nesta ordem:
- a Etapa 19 passa a gerar as imagens no build, **com o texto de hoje**, e o resultado deve parecer igual ao atual;
- a Etapa 20 muda o texto, e as imagens mudam com ele.

Primeiro se troca o mecanismo sem mudar o resultado; depois se muda o resultado. Assim, cada pull request se revisa por uma pergunta só.

As duas vêm depois da Etapa 18, porque mexem nos mesmos arquivos de texto e mudam o currículo, cujo tamanho a Etapa 18 passa a mostrar.

Os fatos abaixo foram conferidos no `main` em 30/11/2026 (commit `75c9c3b`).

---

## Etapa 19: imagens de prévia geradas no build

**Objetivo:** as quatro imagens de prévia da página inicial (1200 × 630 px) passam a ser geradas pelo build, a partir dos mesmos textos da página, nos mesmos endereços de hoje, e parecem iguais às atuais.

**Como.** O build já abre o Chrome pelo Playwright para imprimir os currículos (`cvs()` em `ci/build.py`): monta um HTML numa pasta temporária, com as fontes, serve essa pasta num servidor local e a imprime. A imagem de prévia segue o mesmo caminho, com uma captura de tela no lugar da impressão.

**O que muda**
- **Modelo novo**, `src/preview.html`, com a composição das imagens atuais:
  - o lema *Sapientis est ordinare* em Cinzel dourado, escrito uma vez no modelo, como na página;
  - a tradução (`hero.translation`) em EB Garamond itálico, e a atribuição (`hero.author`);
  - o filete, o nome e as áreas (`intro.craft`, unidas por " · ") em Cinzel dourado;
  - as cores de `src/css/tokens.css` e as fontes de `static/fonts/`. Nada de fora do site.

  O modelo não é publicado: serve só para gerar a imagem.
- **`ci/build.py`:**
  - uma função gera `og.png` (inglês) e `og-pt.png`, `og-es.png` e `og-it.png`, os mesmos nomes de hoje, para não quebrar prévias já guardadas pelo LinkedIn e por outros sites. A tabela `IMAGES` não muda;
  - a abertura do Chrome, hoje dentro de `cvs()`, passa a uma função comum às duas tarefas, sem repetir código. O Chrome abre uma vez só, se der sem complicar;
  - a captura espera as fontes (`document.fonts.ready`), como o currículo, e tem 1200 × 630 px exatos.
- **`static/`:** saem `og.png` e `og-{pt,es,it}.png`. Fica `og-gratiarum.png`, que é toda em latim e não muda com o posicionamento.
- **Testes,** em `tests/test_static.py`:
  - as quatro imagens existem, são PNG de 1200 × 630 px e são as que a página de cada idioma aponta em `og:image`. Os testes atuais de `og:image` continuam valendo;
  - o HTML que o build monta para cada idioma contém a tradução, a atribuição e cada item de `intro.craft` daquele idioma. Assim a imagem não pode voltar a ter um texto escrito à mão;
  - o `image_alt` de `[meta]` cita cada item de `intro.craft`, para que o texto alternativo não fique para trás quando as áreas mudarem.
- **README:** na estrutura de pastas, o modelo novo; em "What the site does", uma linha dizendo que as prévias são geradas no build.

**Fora do escopo:**
- a imagem da *Gratiarum actio*;
- uma imagem própria para cada artigo, que continuam usando a da página inicial;
- mudar o desenho ou o texto das imagens (o texto é a Etapa 20);
- o `ci/monitor.py`, que já confere `og.png` e `og-pt.png`.

**Pronto quando:**
- as imagens geradas, postas lado a lado com as atuais, parecem iguais, em comparação aprovada por Arthur. Igualdade de pixels não é exigida, porque a renderização de fontes muda entre máquinas;
- na sessão, conferido sem commit, o lema mais longo da Etapa 20 ("DevSecOps · Segurança de aplicações · IA aplicada") cabe na imagem nos quatro idiomas;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas;
- depois do merge, a conferência no ar passa.

**O que Arthur precisa entender:**
- por que um arquivo gerado é melhor que um feito à mão quando repete um texto que existe em outro lugar: uma fonte de verdade só;
- por que o build reaproveita o Chrome do currículo em vez de usar uma biblioteca de desenho;
- por que primeiro trocar o mecanismo mantendo o resultado e só depois mudar o resultado;
- por que os nomes dos arquivos não mudam.

---

## Etapa 20: o posicionamento no texto do site

**Objetivo:** a página inicial, o currículo e as imagens de prévia apresentam Arthur com o eixo decidido: DevSecOps, segurança de aplicações e IA aplicada, nessa ordem. Tudo nos quatro idiomas, sem afirmar nada que o repositório e a experiência dele não comprovem.

**O que muda.** Os textos abaixo estão em português, aprovados por Arthur em 30/11/2026. As outras três línguas são traduções fiéis, a aprovar no pull request. As chaves são as de `src/content/{pt,en,es,it}.toml`.
- **`intro.craft`:** `["DevSecOps", "Segurança de aplicações", "IA aplicada"]`. Muda junto a linha da apresentação, a do currículo e, pela Etapa 19, a das imagens de prévia.
- **`[meta]`:**
  - `title`: "Arthur Cei Corrêa — DevSecOps, segurança de aplicações e IA aplicada";
  - `description`: "Portfólio de Arthur Cei Corrêa, estudante de Engenharia de Software na FIAP, com foco em DevSecOps, segurança de aplicações e IA aplicada. Projetos, competências e currículo.";
  - `image_alt`: "Sapientis est ordinare — Arthur Cei Corrêa: DevSecOps, segurança de aplicações, IA aplicada".
- **`intro.summary`:** "Estudante de Engenharia de Software na FIAP, com foco em DevSecOps: entrega automatizada, com a segurança verificada desde o pipeline. Estudo IA aplicada com o mesmo cuidado. Estagiei em DevOps na Vivo de agosto de 2024 a dezembro de 2025: observei, estudei e contribuí sob supervisão."
- **"Busco"** (`intro.glance`): "Estágio ou vaga júnior em DevSecOps, segurança de aplicações ou engenharia de plataforma; também IA aplicada".
- **Competências**, na nova ordem:
  1. **"DevSecOps e nuvem"** (antes "DevOps e nuvem"): "Azure DevOps, CI/CD (Jenkins, GitHub Actions), Docker, Docker Compose, Git; neste site: análise estática (CodeQL), atualização de dependências (Dependabot), ações presas por hash de commit, política de segurança de conteúdo e cabeçalhos de segurança na Cloudflare, geridos por Terraform; noções de Terraform e Kubernetes (estágio); AWS e Azure (laboratórios)."
  2. **"Segurança e redes"**, com o texto de hoje, inclusive a ressalva "Área de estudo, com aplicação prática em projeto acadêmico".
  3. **"Testes e verificação"** (antes "Testes"): "JUnit, xUnit e Cucumber (BDD); testes manuais, com plano e evidências, e testes automatizados; neste site: pytest, Playwright, axe-core e Lighthouse no pipeline."
  4. "IA aplicada e dados", "Sistemas operacionais", "Linguagens" e "Bancos de dados", com os textos de hoje.
- **Projetos,** na nova ordem: Frio Solidário (segurança da API), Este site (DevSecOps), Vinheria Agnello e SellOut EasyTrack. No projeto "Este site":
  - `summary`: "Portfólio em quatro idiomas, publicado só depois de passar por testes automáticos e verificações de segurança. Concebi e conduzi o projeto.";
  - `stack`: "HTML e CSS, GitHub Pages, GitHub Actions, Python, Playwright, axe-core, Lighthouse, CodeQL, Dependabot, Terraform, Cloudflare.";
  - `problem`: "Um portfólio em quatro idiomas, acessível, sem recursos de terceiros e com a segurança verificada no pipeline, que só é publicado depois de passar por testes automáticos.";
  - `role`: o texto de hoje, com um acréscimo antes da última frase: "Defini também as defesas: política de segurança de conteúdo restritiva, ações presas por hash de commit, alertas do CodeQL tratados um a um e cabeçalhos de segurança definidos em Terraform." A frase "Usei IA como ferramenta para escrever o código." fica.
- **`src/layout.html`,** dados estruturados (`knowsAbout`): `["DevSecOps", "Application Security", "Applied AI", "CI/CD", "Docker", "Kubernetes", "Terraform", "Azure DevOps", "CodeQL", "Java", "Python", "C#"]`.
- **README,** linha 5: "Personal portfolio of Arthur Cei Corrêa — DevSecOps, application security and applied AI."
- **Testes:** só se algum teste atual verificar o texto ou a ordem que muda; o pull request explica cada ajuste. Os testes da Etapa 19 já garantem que a imagem e o texto alternativo acompanham `intro.craft`.

**O que não entra:**
- "engenheiro de IA" ou "segurança de IA" como título, enquanto nenhum projeto os sustentar;
- certificações, métricas ou ferramentas que não estejam no repositório ou na experiência de Arthur, como manda o `CLAUDE.md`.

**Fora do escopo:**
- os artigos;
- as páginas de privacidade e de agradecimento;
- o desenho das imagens de prévia (Etapa 19);
- trocar o título e o resumo do perfil no LinkedIn e no GitHub, que cabe a Arthur, fora do repositório.

**Pronto quando:**
- os textos estão nos quatro idiomas, com as traduções aprovadas por Arthur;
- `make build`, `make lint` e `make test` passam, com as linhas de resumo coladas no pull request, e o Lighthouse mantém as notas;
- o pull request traz:
  - capturas antes e depois da apresentação, das competências e dos projetos, em `/pt/` e `/en/`, em 390 px e 1440 px;
  - as quatro imagens de prévia novas;
  - a primeira página do currículo em português, antes e depois.

**O que Arthur precisa entender:**
- por que um eixo convence mais que três áreas com o mesmo peso;
- por que cada competência nova aponta para onde foi aplicada ("neste site", "estágio", "laboratórios");
- por que a IA aplicada ficou, mas em terceiro lugar;
- por que o currículo e as imagens mudaram sem que ninguém os editasse.

---

## Depois da reformulação (conteúdo)

- Competências ligadas às provas: cada grupo diz onde foi usado, com link para o projeto (adiada por Arthur em 30/11/2026).

As outras três ideias desta lista viraram as Etapas 16, 17 e 18. A que restou passou, em 02/12/2026, à seção Capture do [roteiro](ROADMAP.md#capture), onde aguarda a triagem.
