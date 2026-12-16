---
name: dattu-revisao-producao
description: "Revisão e auditoria rigorosa de código da Dattu antes de subir para produção (main). Usar SEMPRE que o usuário pedir para revisar algo para produção, auditar um PR/branch antes do merge na main, perguntar se 'pode subir', 'está pronto para produção', 'preparar para deploy/release', ou revisar um merge em beta/main. Orquestra subagentes especialistas (correção, segurança, banco/migrations, compatibilidade de deploy, gates) e verifica cada achado antes de reportar. Somente leitura: não corrige, não faz merge, não faz push e não faz deploy sem pedido explícito."
---

# Revisão para produção — Dattu

Objetivo: **nenhuma mudança chega à produção quebrando o sistema.** Na dúvida, o veredito
é REPROVADA ou INCOMPLETA, nunca APROVADA. Rigor máximo mesmo em diff pequeno: diff de
3 linhas numa migration ou num guard de auth é risco alto.

Contexto fixo da Dattu (conferir no repositório, pode ter mudado):
- Repos `<org>/<repo-back>` (NestJS 11 + Prisma 6 + Postgres + Redis/BullMQ +
  socket.io) e `<org>/<repo-front>` (Next 15 + React 19 + next-auth + React Query).
- Fluxo de branches: `dev` → `beta` → `main`. Push na `main` gera a imagem no GHCR
  (CI `imagem`), e o deploy é `bash deploy/troca.sh back|front` no servidor (ADR-0066).
- Deploy **azul/verde**: a migration roda **com a versão anterior ainda no ar**, e as duas
  versões convivem por alguns segundos. Logo: migration e nomes/payloads de job do BullMQ
  precisam ser compatíveis com a versão anterior (expandir → migrar → contrair).
- Instruções de cada repo: `AGENTS.md` (OpenSpec primeiro), `docs/gotchas.md`,
  `docs/adr/`. Leia antes de julgar algo "errado" — várias esquisitices são de propósito.
- Máquina do usuário trava com jest/eslint pesados: seguir a memória `testes-lint-leves`.

## 1. Fixar o que será revisado

1. Descobrir repo(s), branch candidata e alvo (normalmente `origin/main`). Rodar
   `git fetch origin` (só leitura) e fixar os SHAs: `BASE=$(git merge-base origin/main HEAD)`
   e `HEAD` exato. Tudo no relatório refere-se a esses SHAs.
2. Se for PR, ler com `gh pr view <n> --json title,body,files,commits,baseRefName,headRefOid`
   e `gh pr checks <n>`. Conferir que o SHA do PR é o mesmo que está sendo revisado.
3. Listar o diff: `git diff --stat $BASE..HEAD` e `git log --oneline $BASE..HEAD`.
   Se houver alteração local não commitada, avisar: ela **não** faz parte do que vai subir.
4. Se back e front mudam juntos, revisar os dois e a **ordem de deploy** entre eles.
5. Ver se existe demanda DEVFLOW/OpenSpec associada (`openspec/changes/<dev-xxx>`) para
   saber a intenção e os critérios de aceite. Sem intenção clara, perguntar antes.

## 2. Classificar o risco por superfície

Marcar cada superfície tocada (um arquivo pode ativar várias):

| Superfície | Sinais no diff | Subagente |
| --- | --- | --- |
| Lógica / regressão | qualquer `src/` | `revisor-correcao-dattu` |
| Auth, permissão, multi-conta (`accountId`), segredos, uploads, webhooks, socket | guards, decorators, controllers, `.env*`, `auth`, `jwt`, `webhook`, gateway | `auditor-seguranca-dattu` |
| Banco | `prisma/schema.prisma`, `prisma/migrations/**`, SQL cru, seeds/backfills | `auditor-banco-dattu` |
| Deploy / compatibilidade entre versões | Dockerfile*, `docker-compose*`, `deploy/**`, `nginx`, CI, envs novas, jobs/filas BullMQ, contrato de API usado pelo front, `NEXT_PUBLIC_*`, `next.config` | `auditor-deploy-dattu` |
| Gates (build/test/lint/tsc) | sempre | `verificador-gates-dattu` |
| Interface | `src/app`, componentes do front | skill `ui-ux-visual-auditor` (só se houver tela nova/alterada) |

Risco **alto** automático: migration, auth/permissão, dinheiro (orçamento, pedido,
venda, plano), dados pessoais/LGPD, envio em massa (WhatsApp/e-mail/disparos),
infraestrutura de deploy, mudança em job/fila. Nesses casos todos os subagentes
pertinentes rodam, sem exceção.

## 3. Rodar os subagentes em paralelo

Disparar numa única mensagem os subagentes das superfícies marcadas (o
`verificador-gates-dattu` sempre). Cada prompt deve conter: caminho do repo/worktree,
`BASE` e `HEAD`, lista de arquivos da superfície, intenção da mudança e a regra
"somente leitura". **Não passar sua hipótese** — passar o código, para a leitura não
ficar ancorada na sua. Para diffs grandes, dividir por módulo em mais de um subagente.

Enquanto rodam, fazer sua própria leitura do diff inteiro (não delegar 100%).

## 4. Verificar cada achado antes de reportar

Subagente erra com a mesma confiança com que acerta. Para cada achado **bloqueante ou
alto**:
1. Abrir o arquivo e a linha na revisão `HEAD` e confirmar que o código é aquele.
2. Montar o cenário concreto (entrada/estado → resultado errado). Se der, provar com
   teste focado ou script em dados sintéticos (nunca em banco de produção).
3. Se não confirmar, rebaixar para "hipótese" ou descartar — dizendo por quê.
4. Em caso de dúvida séria, lançar o `verificador-achados-dattu` com o achado e o
   código (não a sua conclusão) para uma segunda leitura adversarial.

## 5. Checklist obrigatório (marcar cada item com evidência ou "não se aplica")

Ver [references/checklist.md](references/checklist.md). Nenhum item pode ficar em
branco; "não verifiquei" é pendência, não aprovação.

## 6. Relatório e veredito

Usar o modelo [references/relatorio.md](references/relatorio.md). Regras:
- **APROVADA**: zero bloqueante, zero alto aberto, gates obrigatórios executados e
  verdes no SHA revisado (local ou CI do mesmo SHA), checklist completo, plano de
  deploy e de volta definidos.
- **REPROVADA**: qualquer bloqueante ou alto confirmado, ou gate obrigatório vermelho.
- **INCOMPLETA**: algo obrigatório não pôde ser verificado (gate não rodou, CI
  pendente, diff fora do alcance, intenção desconhecida). Dizer exatamente o que falta.
- Achados primeiro, ordenados por severidade, cada um com `arquivo:linha`, cenário e
  correção sugerida. Depois: o que foi verificado, o que não foi, e riscos residuais.
- Nunca dizer "sem bugs". Dizer "nenhum achado no escopo verificado".
- Se o usuário quiser compartilhar com o time, oferecer publicar o relatório.

## 7. Limites (inegociáveis)

- Revisão é **somente leitura**. Corrigir só se o usuário pedir, e aí em commit
  separado, com nova revisão do que mudou.
- Não fazer merge, push, aprovar PR, mexer em CI, rodar migration ou acessar produção.
- Não rodar comandos que alterem banco (`migrate dev`, `migrate reset`, `db push`) —
  nem em banco local sem o usuário pedir.
- Aprovação da revisão **não é** autorização de deploy. O deploy segue a skill
  `dattu-deploy-vps`, com o OK explícito do usuário (e do responsável pela infraestrutura, conforme `deploy/troca.sh`).
