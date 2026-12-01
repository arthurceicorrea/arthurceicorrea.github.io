# Kit de auditoria para o Claude Code

Este kit organiza uma auditoria em três fases, ao fim da qual o Claude Code emite um juízo fundamentado: **reescrever o projeto do zero ou reformá-lo**. O juízo leva em conta as ideias novas que vão além da concepção original e preserva a identidade visual em qualquer cenário.

## Conteúdo

```
.claude/commands/
  auditoria-mapa.md       → /auditoria-mapa       (fase 1)
  auditoria-exame.md      → /auditoria-exame      (fase 2)
  auditoria-veredito.md   → /auditoria-veredito   (fase 3)
auditoria/
  REGRAS.md      regras que o Claude Code obedece em todas as fases
  CONTEXTO.md    o que só você sabe: preencha antes de começar
  AUDIT.md       registro vivo dos achados e do veredito
```

## Preparação

1. **Crie uma branch própria** para a auditoria, a fim de manter o histórico limpo:
   ```
   git checkout -b auditoria
   ```
2. **Copie o conteúdo do kit para a raiz do repositório**, de modo que as pastas `.claude/` e `auditoria/` fiquem ao lado do código. Se o projeto já tiver uma pasta `.claude/commands/`, apenas acrescente os três arquivos a ela.
3. **`auditoria/CONTEXTO.md` já está completo**, com as cinco ideias novas, as prioridades, a identidade visual e as restrições. Se algo mudar, edite-o antes da fase em que a mudança importar.

## Execução

Abra o Claude Code na raiz do repositório. Para um juízo desta importância, convém usar o modelo mais capaz disponível (comando `/model`).

**Fase 1: reconhecimento** (uma sessão)
```
/auditoria-mapa
```
Ao fim, ele proporá um plano e a lista de exames a fazer.

**Fase 2: exame** (uma sessão por dimensão)

Antes de cada exame, limpe o contexto com `/clear` ou abra uma sessão nova. Os achados ficam em `AUDIT.md`, de modo que nada se perde.
```
/auditoria-exame arquitetura
/auditoria-exame regras-de-negocio
/auditoria-exame nova-visao
/auditoria-exame identidade-visual
...
```
Siga a ordem proposta no plano. Também é possível restringir o escopo, por exemplo `/auditoria-exame qualidade backend`. Sem argumento, o comando retoma a próxima dimensão pendente.

**Fase 3: veredito** (uma sessão, com contexto limpo)
```
/auditoria-veredito
```

## Recomendações

- **Leia o `AUDIT.md` entre as fases.** Se algum achado lhe parecer errado ou exagerado, diga-o ao Claude Code na sessão seguinte. Você conhece circunstâncias que o código não revela.
- **Não pule a dimensão `nova-visao`.** Como o projeto vai crescer além do plano original, é ela que mais pesa na decisão.
- **Desconfie de um veredito sem ressalvas.** A seção "O que mudaria este veredito" deve ser concreta; se vier vaga, peça que a refaça.
- **Ao terminar**, se quiser manter o histórico da auditoria, faça commit da pasta `auditoria/` na branch `auditoria`. Caso contrário, basta descartar a branch.
