# Roteiro

Este site é um projeto contínuo, sem etapa final. Todo trabalho entra por este roteiro: uma ideia é anotada, passa por triagem e, se for aceita, vira uma etapa com critério de saída, feita em pull requests. A razão está no [ADR 13](adr/0013-an-open-roadmap-instead-of-a-finite-plan.md); o histórico das Etapas 0 a 15, feitas pelo plano anterior, está em [`PLAN.md`](PLAN.md).

## Como uma ideia vira trabalho

1. **Captura.** A ideia entra como uma linha na seção [Captura](#captura): a data, a ideia em uma frase e de onde veio (uma conversa, um pull request, algo notado no meio de uma tarefa). Ali não se discute nem se implementa nada; anotar só garante que a ideia não se perca e que a tarefa em curso não mude de escopo. Se a ideia surgir no meio de uma tarefa, a linha entra num commit à parte, no ramo dessa tarefa, e a descrição do pull request diz isso.
2. **Triagem.** Arthur decide o destino de cada ideia anotada, de preferência ao escolher a próxima etapa. São quatro destinos:
   - **descartada**: passa a [Descartadas](#descartadas), com a razão;
   - **em espera**: passa a [Em espera](#em-espera), com o gatilho que a traria de volta;
   - **junta-se a uma etapa** que já está na fila;
   - **etapa nova** na fila.

   A triagem aplica o teste de proporcionalidade do [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md): há um gatilho concreto hoje, a ideia cabe na base atual, o custo e a manutenção cabem numa pessoa, as regras do site se mantêm, o site continua funcionando se a peça nova falhar, e uma alternativa menor foi comparada.
3. **Registro de decisão (ADR).** Se a ideia mexe na arquitetura ou numa regra (as do [`CLAUDE.md`](../CLAUDE.md) ou as de um ADR), o ADR é escrito e aceito antes do código, num pull request próprio ou no primeiro da etapa. É ele que diz por que a regra mudou.
4. **Etapa.** Na [Fila](#fila), cada etapa tem objetivo, o que muda e um **critério de saída** que se pode verificar. O detalhe (o que fica fora do escopo, os testes, o que Arthur precisa entender) se escreve aqui ao abrir a etapa, e não antes, porque o que se aprende numa etapa muda a seguinte.
5. **Pull requests.** Uma etapa sai em um ou mais pull requests, um por mudança, com a verificação **Validar** verde ([ADR 6](adr/0006-one-pull-request-per-change-with-required-pipeline.md)). O pull request que cumpre o critério de saída leva a etapa para [Feitas](#feitas), com os números dos pull requests.

Uma etapa de cada vez está em curso. A ordem da fila é a de Arthur, e muda na triagem.

## Captura

Ideias ainda sem triagem, uma por linha: data, ideia, origem.

- 30/11/2026 — Competências ligadas às provas: cada grupo de competências diz onde foi usado, com link para o projeto. Origem: lista "Depois da reformulação" de [`PLAN.md`](PLAN.md), adiada por Arthur em 30/11/2026.

## Fila

Em curso: nenhuma. A próxima é a A.

As etapas A a D vêm da revisão do projeto feita em 01/12/2026, que recomendou reformar a base atual em vez de recomeçar, na ordem das prioridades de Arthur: primeiro o que destrava as ideias, depois a publicação a partir do Obsidian, depois os projetos a partir do GitHub. A etapa E reúne as Etapas 16 a 20 do plano anterior e os ajustes de estética; pode ser feita depois de A, em qualquer ordem, intercalada com as outras.

### A. Base de trabalho

**Objetivo:** que o desenvolvimento funcione sem falhas na máquina de Arthur, que é Windows, e que o pipeline esteja pronto para receber automações.

**O que muda**
1. Os pull requests abertos do Dependabot, mesclados.
2. Desenvolvimento no Windows: fins de linha normalizados por um `.gitattributes`; o Lighthouse fora das dependências que o `npm ci` instala localmente (ele só roda no pipeline); o teste que falha sempre no Windows, corrigido; um equivalente do `make` em PowerShell.
3. As versões do Python e do Node no pipeline alinhadas às da máquina de Arthur, antes de o Node 22 sair do suporte, em 30/04/2027.
4. Pipeline pronto para automações: grupos de concorrência separados para pull requests e para a publicação; a credencial do `checkout` fora do disco; cada segredo só no passo que o usa; o plano do Terraform restrito, para não rodar código de um pull request com credenciais; auditoria das dependências no pipeline.
5. Um verificador para o Python (`ruff check`), antes dos módulos que vão tratar dados vindos de fora.
6. Licença: o MIT limitado ao código, para que o GitHub e quem lê o repositório vejam o mesmo que o README diz, e a licença dos textos decidida por Arthur.

**Critério de saída:** `make setup`, `make lint`, `make build` e `make test`, ou os equivalentes em PowerShell, passam no Windows de Arthur, sem nenhuma falha conhecida.

### B. Rede de segurança para conteúdo que não é escrito à mão

**Objetivo:** antes de o site receber textos e dados por importação, que os testes apanhem o que hoje só a revisão humana apanha.

**O que muda**
1. Regras do build e do conteúdo: o detector de dados pessoais mais largo (telefones em mais formatos) e aplicado ao HTML inteiro e ao feed; `tests/published.txt` só pode crescer em relação ao do `main`; um teste para cada recusa do build que hoje não tem; colisões de endereço e de identificador recusadas pelo próprio build; a paridade entre idiomas recusa texto vazio e tipo trocado.
2. Testes: casos negativos da paridade (um item que some num idioma tem de ser apanhado); o conteúdo do portfólio (projetos, formação, competências, datas por extenso) conferido na página, e não só no currículo; foco visível e link "Ir para o conteúdo" testados; um site de testes com conteúdo forjado, para exercitar as regras que dependem da quantidade de conteúdo, como o limite de três artigos na página inicial.
3. Os ADRs antes do código: conteúdo que vem de fora (o modelo de segurança deixa de supor que tudo é escrito por Arthur); a revisão do [ADR 11](adr/0011-articles-in-markdown-in-english-built-by-the-same-script.md) para o fluxo do Obsidian; o build dividido em módulos, no lugar do gatilho de 800 linhas do ADR 11.

**Critério de saída:** uma lista de defeitos plantados de propósito, escrita na própria etapa, é toda apanhada pelos testes. Ela inclui, no mínimo: a verificação de paridade que nunca acusa falta; a página inicial com dois artigos em vez de três; um projeto sem o resumo; um projeto sem o papel de Arthur; datas em italiano no formato inglês; a página sem o link "Ir para o conteúdo"; o foco sem contorno; o portfólio mostrando só dois projetos.

### C. Artigos e pesquisas a partir do Obsidian

**Objetivo:** Arthur escreve no Obsidian e publica com um comando e um pull request, sem criar arquivos no repositório à mão. Pesquisas entram na mesma coleção dos artigos, com as mesmas regras.

**O que muda**
1. Os artigos como coleção: cabeçalho em YAML, como o Obsidian escreve; `slug` como campo, e não mais o nome do arquivo; os campos `kind` (artigo ou pesquisa), `category`, `tags` e `publicar`; o build dividido por responsabilidade à medida que cresce.
2. O corpo: notas de rodapé, realce de código e imagens com texto alternativo obrigatório; *wikilinks* convertidos em links, e o resto da sintaxe própria do Obsidian recusado com arquivo e linha; os testes do corpo ajustados para isso; os dois artigos de hoje migrados, sem mudar de endereço.
3. Os componentes do corpo (tabelas, figuras, notas, código) e o rótulo de categoria, dentro dos tokens e da regra tipográfica do [ADR 9](adr/0009-cinzel-only-where-the-page-is-an-inscription.md); a receita das fontes, que hoje são subconjuntos sem registro de como foram feitos.
4. O importador, `ci/obsidian.py`, que lê só uma pasta de publicação, ignora toda nota sem `publicar: true`, passa o texto pelo detector de dados pessoais e abre o pull request; no `CLAUDE.md`, uma seção sobre os resumos e as traduções feitos na autoria.

**Critério de saída:** um texto escrito no Obsidian chega ao ar só pelo comando e pelo pull request, sem nenhum arquivo criado à mão; e um teste prova que uma nota sem `publicar: true`, na mesma pasta, fica de fora.

### D. Projetos a partir do GitHub

**Objetivo:** a página inicial mostra os repositórios fixados no perfil do GitHub, e uma página nova lista os projetos próprios e as contribuições, sem inclusão manual.

**O que muda**
1. Antes da página nova: os testes organizados por tipo de página, numa tabela, em vez de famílias copiadas; o axe, o Lighthouse e o monitoramento lendo a lista de páginas do `sitemap.xml`.
2. O modelo de projetos: os dados que não mudam com o idioma, identificados pelo repositório, e os textos traduzidos, pelo mesmo identificador; a curadoria (papel de Arthur, seção, duplicatas, o que esconder); os dados da pessoa fora da moldura comum.
3. Um GitHub App e o auto-merge, com o ADR das automações. O ruleset do `main` continua como está ([ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md)).
4. Um workflow diário grava um instantâneo dos dados do GitHub no repositório e abre um pull request; o build continua sem rede e sem token. Os links permitidos e os projetos do currículo passam a sair do instantâneo e da curadoria.
5. A página de projetos, com as seções de projetos próprios e de contribuições, a variante compacta de um projeto e os rótulos; o sumário do celular revisto.

**Critério de saída:** fixar ou desafixar um repositório no perfil chega ao site no dia seguinte, sem intervenção; e a página de projetos tem a mesma cobertura de testes que as outras, pela tabela de tipos de página.

### E. O plano anterior e a estética

**Objetivo:** concluir o que o plano anterior deixou escrito e não feito, e os ajustes de estética. Pode ser feita depois de A, em qualquer ordem.

**O que muda**
1. A Etapa 16 de [`PLAN.md`](PLAN.md) (texto da página de privacidade), como está escrita, decidindo junto duas configurações da Cloudflare fora do Terraform que afetam o que a página promete: o cache de 4 horas no navegador e o Network Error Logging.
2. As Etapas 17 (atalho `/cv`) e 18 (formato e tamanho nos links de download), como estão escritas.
3. A Etapa 19 (imagens de prévia geradas no build), **reescrita antes de ser feita**: prévias no estilo do ADR 9, e uma por artigo.
4. A Etapa 20 (posicionamento no texto do site): **bloqueada**, ver abaixo.
5. A hierarquia da página no celular; a medida das páginas de texto (caracteres por linha); a página 404 dentro da regra tipográfica, reaproveitando a base; o ADR 9 revisto nesses pontos.

**Critério de saída:** o de cada etapa em `PLAN.md`, para as 16 a 18; o que for escrito ao reescrever a 19 e a 20; para o item 5, o que for escrito ao abrir a etapa.

### Bloqueada: Etapa 20, o posicionamento

A Etapa 20 de [`PLAN.md`](PLAN.md), aprovada em 30/11/2026, apresenta Arthur com o eixo "DevSecOps, segurança de aplicações e IA aplicada", nessa ordem. Em 01/12/2026, Arthur disse buscar estágios na área de dados e IA. Os dois não dizem o mesmo, e a escolha é só de Arthur.

Desbloqueia quando Arthur decidir o eixo. Se ele mudar, a Etapa 20 é reescrita antes de ser feita, e a 19 passa a gerar as prévias com o texto novo.

## Em espera

Ideias aceitas na triagem, mas sem gatilho hoje. Cada uma volta à fila quando o gatilho se cumprir.

- **Repositório privado para os rascunhos**, sincronizado pelo Obsidian, com o mesmo importador rodando num workflow. Gatilho: Arthur querer publicar sem o computador.
- **Fórmulas** (em MathML, geradas no build) **e diagramas.** Gatilho: o primeiro texto que os use. Diagramas com Mermaid só com um ADR, pelo peso que trazem.
- **IA em tempo de execução** (assistente ou busca no site). Gatilhos e condições no [ADR 12](adr/0012-proportionality-nothing-heavier-without-a-concrete-trigger.md).
- **Ajustes menores de pipeline, borda e testes**, feitos quando o arquivo for tocado por outra razão: detecção de deriva da configuração da Cloudflare; o Lighthouse mais leve no pipeline e uma pré-visualização do site montado; versões fixadas onde ainda faltam (executor, Chrome, séries do Python e do Node), hashes nas dependências do Python e um período de espera no Dependabot; o Dependabot vigiando também as versões de ambiente; o validador do W3C sem o instalador que baixa Java; registro CAA, isolamento de origem e um `connect-src` mais estreito; pequenas repetições e derivas de nome nas ferramentas; testes que comparam marcação como texto; testes das próprias ferramentas do pipeline.

## Descartadas

Ideias que a triagem recusou, uma por linha: data, ideia, razão. Nenhuma por enquanto.

## Feitas

- Etapas 0 a 15: a reformulação do site, de 16 a 30/11/2026, registrada em [`PLAN.md`](PLAN.md).
