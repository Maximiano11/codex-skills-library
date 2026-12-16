# Checklist de produção — Dattu

Marque cada item: **OK** (com evidência: comando, arquivo:linha, link do CI),
**FALHA** (vira achado), **N/A** (com motivo) ou **PENDENTE** (vira INCOMPLETA).

## A. Escopo e intenção
- [ ] SHAs `BASE` e `HEAD` fixados; o que vai para a `main` é exatamente o revisado.
- [ ] Nenhum commit estranho no range (merge de outra feature, arquivo de debug, `ck.tsx`, prints, dumps).
- [ ] Intenção conhecida (DEVFLOW / OpenSpec / PR) e o diff faz só isso.
- [ ] OpenSpec: se o comportamento mudou, há `openspec/changes/<dev-xxx>` e
      `npx @fission-ai/openspec@2.3.0 validate --all --strict` passa.

## B. Gates (no SHA revisado)
- [ ] Back: `npm run build` (nest build) passa.
- [ ] Back: testes afetados passam (`npx jest <arquivos> --runInBand`); CI do mesmo SHA verde.
- [ ] Front: `npm run build` (next build, valida tipos) passa — ou CI do mesmo SHA verde.
- [ ] Front: `npm test` (vitest) afetado passa.
- [ ] `tsc --noEmit` / eslint focados nos arquivos alterados sem erro novo.
- [ ] Prisma: `npx prisma validate` e `npx prisma generate` sem erro quando o schema mudou.
- [ ] Sem segredo no diff (`.env`, token, chave, senha, URL com credencial). `gitleaks` se disponível.

## C. Banco e migrations (deploy azul/verde: migration roda com a versão ANTERIOR no ar)
- [ ] Toda mudança no `schema.prisma` tem migration correspondente, e vice-versa.
- [ ] Migration **compatível com a versão anterior**: só expandir (coluna nova nullable ou
      com default, tabela nova, índice novo). Remover/renomear coluna ou tabela, mudar tipo,
      tornar NOT NULL → só em deploy posterior (contrair), quando nada mais lê o antigo.
- [ ] Nenhum `DROP INDEX` dos índices parciais que só existem em SQL
      (listados em `docs/gotchas.md`).
- [ ] Índice em tabela grande: avaliar `CREATE INDEX CONCURRENTLY` (fora de transação) ou janela.
- [ ] `UPDATE`/backfill em massa: em lotes, idempotente, sem travar tabela quente.
- [ ] SQL cru: tabelas snake_case, colunas camelCase com aspas.
- [ ] Nome da pasta da migration em ordem cronológica depois da última da `main`.
- [ ] Backup existe antes (o `troca.sh` faz; `--sem-backup` só com motivo).
- [ ] Dados: a migration não apaga nem sobrescreve dado de cliente sem plano de volta.

## D. Compatibilidade entre versões e deploy
- [ ] Jobs BullMQ: nome de fila/job e formato do payload compatíveis nos dois sentidos
      (job antigo processado pela versão nova e vice-versa). Job de nome desconhecido volta à fila.
- [ ] Contrato de API: o front que está no ar continua funcionando com o back novo
      (campos removidos/renomeados, status codes, rotas). Definir ordem: normalmente **back antes do front**.
- [ ] Todo controller novo com prefixo `v1/` (não há `setGlobalPrefix`).
- [ ] Variável de ambiente nova: existe no `.env.example`, tem default seguro e foi
      combinado quem cria no servidor ANTES do deploy. Front: `NEXT_PUBLIC_*` é pública
      (vai no bundle) e precisa estar nas `vars` do repositório para a imagem do CI.
- [ ] Front não recebe `TOKEN_JWT` nem outro segredo.
- [ ] Mudança em Dockerfile → rodar `scripts/ops/validar-imagens-f1a.sh` (ADR-0066).
- [ ] Mudança em `deploy/`, nginx, compose ou CI → revisão dedicada; nunca `up -d` sem
      `--no-deps`, nunca restart do nginx (só reload).
- [ ] Rotas de saúde (`/v1/health*`, `/api/health`) intactas.
- [ ] Workers/timers/repetíveis novos respeitam a promoção (só ligam na cor ativa).
- [ ] Webhooks externos (WhatsApp Evolution/Z-API, Meta, Luma, Google) continuam aceitos.

## E. Segurança e dados
- [ ] Toda query/rota nova filtra por `accountId` da conta do usuário (isolamento multi-conta)
      e não aceita `accountId`/`userId` vindo do corpo/query para decidir acesso.
- [ ] Rota nova tem guard de autenticação e checagem de permissão por usuário/papel.
- [ ] DTO com `class-validator`; nada de `any` chegando ao Prisma sem validação.
- [ ] Socket: entrada em sala exige login e pertencer à conta.
- [ ] Upload: tipo/tamanho validados; URL assinada do S3 com expiração.
- [ ] Logs não imprimem token, senha, telefone completo ou conteúdo de mensagem desnecessário.
- [ ] LGPD: dado pessoal novo tem finalidade; política de privacidade afetada? (consultar o revisor jurídico).

## F. Comportamento e regressão
- [ ] Chamadores de toda função/serviço alterado conferidos (`grep`), inclusive jobs e MCP.
- [ ] Estados de erro: o que acontece com timeout, null, lista vazia, integração fora do ar.
- [ ] Concorrência: dois usuários/dois workers ao mesmo tempo; transação onde precisa.
- [ ] Envio em massa (disparos, mensagens programadas, follow-up): não duplica, não envia para optOut.
- [ ] Valores monetários sem float solto; arredondamento consistente.
- [ ] Datas/fuso (BRT vs UTC) corretos em agendamentos e relatórios.
- [ ] Front: estados de carregando/vazio/erro; invalidação de cache do React Query.

## G. Operação
- [ ] Plano de deploy escrito: ordem (back/front), migration, envs, janela (fora do pico
      se houver migration pesada).
- [ ] Plano de volta: `bash deploy/volta.sh back|front`. Se a migration não for reversível,
      dizer que a volta do código **não** desfaz o banco (só o backup).
- [ ] Como verificar depois: rotas/telas para testar, logs a olhar, métrica de erro.
- [ ] Depois de em produção: arquivar a mudança OpenSpec.
