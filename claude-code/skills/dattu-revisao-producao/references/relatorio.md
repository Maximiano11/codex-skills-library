# Modelo de relatório de revisão para produção

```markdown
# Revisão para produção — <título curto> (<DEV-xxx>)

**Veredito: APROVADA | REPROVADA | INCOMPLETA**  ·  Risco: baixo | médio | alto
Repo(s): <back/front>  ·  Branch: <branch>  ·  BASE <sha8> → HEAD <sha8>  ·  <data>

## Achados
| # | Sev. | Onde | Problema | Cenário que quebra | Correção sugerida | Status |
|---|------|------|----------|--------------------|-------------------|--------|
| 1 | BLOQUEANTE | src/x.ts:42 | ... | entrada/estado → resultado | ... | confirmado / hipótese |

Severidades: **BLOQUEANTE** (quebra produção, perde/vaza dado, migration incompatível),
**ALTO** (bug provável em fluxo real, falha de segurança), **MÉDIO** (bug em caso raro,
falta de teste em ponto crítico), **BAIXO** (melhoria sem risco imediato).

## Gates executados
| Gate | Comando | Resultado | SHA |
|------|---------|-----------|-----|

## Checklist
Resumo por seção (A–G) com OK / FALHA / N/A / PENDENTE e evidência dos itens relevantes.

## Plano de deploy
1. Ordem: ...
2. Envs a criar no servidor antes: ...
3. Migration: ... (compatível com a versão anterior? sim/não, por quê)
4. Comando: `bash deploy/troca.sh back` → conferir → `bash deploy/troca.sh front`

## Plano de volta
`bash deploy/volta.sh <app>` — o que ela desfaz e o que não desfaz.

## Verificação pós-deploy
Telas/rotas, logs, sinais de problema e o que fazer se aparecerem.

## Não verificado / riscos residuais
...
```
