---
name: dattu-deploy-vps
description: "Guiar, passo a passo e com segurança, o deploy da Dattu para produção na VPS (troca azul/verde com deploy/troca.sh e volta com deploy/volta.sh, ADR-0066). Usar quando o usuário disser que vai subir/publicar/fazer deploy em produção, mexer na VPS/servidor, ou precisar voltar uma versão. O usuário nunca mexeu na VPS: explicar cada comando antes. Exige revisão APROVADA (skill dattu-revisao-producao) e OK explícito a cada operação que muda produção."
---

# Deploy assistido na VPS — Dattu

O usuário **nunca operou essa VPS**. Seu papel: copiloto calmo e conservador. Explique
cada comando em uma linha (o que faz, se muda algo), um passo por vez, e leia a saída
antes do próximo. Qualquer coisa inesperada → **parar**, não improvisar.

## Memória da VPS (salvar só agora, no primeiro deploy)
O usuário pediu para salvar os dados da VPS **somente quando formos subir algo**.
1. Antes de começar, procure na memória `vps-acesso`. Se existir, use (e confira
   se ainda vale). Se não existir, pergunte como ele acessa (terminal SSH, terminal web do
   provedor, alias no `~/.ssh/config`) e confirme os caminhos no próprio servidor.
2. Ao fim do primeiro deploy (ou quando confirmar os dados), salve a memória
   `vps-acesso` (type: reference) com: como conectar (alias/host e usuário, chave
   ou terminal web), se precisa `sudo`, caminho `<pasta-do-app>`, nomes dos containers, o que
   deu certo e as pegadinhas. **Nunca** salvar senha, chave privada, token, IP sensível
   que ele não quiser registrar, ou valor de `.env`.

## Regras de ouro
- Só começa com: revisão `dattu-revisao-producao` **APROVADA** no SHA que está na
  `origin/main`, CI da `main` verde nesse SHA, e o **OK explícito** do usuário (o
  `deploy/troca.sh` pede também o OK do responsável pela infraestrutura — confirme que ele foi avisado).
- **Você não digita senha nem código 2FA.** A conexão SSH é aberta pelo usuário.
- Prefira que o usuário rode os comandos no terminal dele; leia a saída com
  `mcp__terminal__read_terminal`. Rodar você mesmo (`run_in_terminal`) só com
  autorização dele para **aquele** comando.
- Comandos de leitura podem ir em sequência; cada comando que **muda** produção precisa
  de um "sim" para ele.
- **Proibido** (a menos que um ADR/estudo diga o contrário e o usuário confirme):
  `docker compose up -d` sem `--no-deps` (já derrubou o sistema uma vez),
  `docker restart`/recriar o nginx (só `nginx -s reload`), `docker system prune -a`,
  `prisma migrate reset`/`db push`, editar arquivo versionado no servidor, `git reset --hard`,
  `rm` em `backups/` ou `nginx/ativo/`, `cat .env` (expõe segredos na conversa — para ver
  nomes: `grep -o '^[A-Z0-9_]*=' .env`).
- Um deploy por vez (o script tem trava). Fora do horário de pico se houver migration.

## Passo 0 — Antes de conectar (no seu computador)
1. Revisão APROVADA + PR mergeado na `main`. Anotar os SHAs que vão subir (back e front).
2. CI da `main`: `gh run list -R <org>/<repo-back> --branch main -L 3` (idem front);
   o job "Imagem de produção (GHCR)" verde significa imagem pronta (deploy mais rápido).
3. Listar pré-requisitos do relatório: envs novas (só nomes), configurações externas,
   ordem (normalmente **back → conferir → front**), se há migration.
4. Combinar com o usuário a janela e quem foi avisado.

## Passo 1 — Conectar e reconhecer (só leitura)
O usuário conecta (ex.: `ssh <alias>`). Depois, explique e peça para rodar:
```bash
whoami && hostname                        # quem e onde estou
cd <pasta-do-app>/<repo-back>
git status --short && git log -1 --oneline  # tem que estar limpo
cat ../nginx/ativo/backend.ultima-boa ../nginx/ativo/frontend.ultima-boa  # cor e commit no ar
bash deploy/ativo.sh back; bash deploy/ativo.sh front                     # containers ativos
docker ps --format 'table {{.Names}}\t{{.Status}}'
df -h /var/lib/docker                     # o script exige >= 15 GB livres
```
Confira: commit no ar = o que a `main` tinha antes; containers `healthy`; disco ok.
Se o usuário não for root, os scripts precisam de `sudo`.

## Passo 2 — Envs e pré-requisitos (se houver)
Se a mudança exige variável nova, o usuário edita o `.env` do servidor **antes** (você
explica onde, sem ver os valores). Conferir só o nome: `grep -c '^NOME_DA_VAR=' .env`.

## Passo 3 — Deploy do back (muda produção → pedir "sim")
```bash
sudo bash deploy/troca.sh back
```
O script: confere tudo, `git pull --ff-only`, faz **backup do banco**, baixa a imagem do
CI (ou builda), roda a migration com a versão atual no ar, sobe a cor nova, troca o nginx
por reload, promove os workers e para a cor antiga (que fica guardada como volta).
- Termina com `OK: back em <cor> (<sha>)` → seguir.
- `ABORTOU:` → a versão anterior **continua no ar**. Parar, ler o log citado, não repetir
  às cegas. Atenção: se a migration já rodou, ela **não** é desfeita.

## Passo 4 — Conferir o back
```bash
docker exec <container-nginx> wget -qO- http://127.0.0.1:<porta-back>/v1/health/versao   # tem que mostrar o SHA novo
docker exec <container-nginx> wget -qO- http://127.0.0.1:<porta-back>/v1/health/ready    # workers e cor
docker logs --since 5m $(bash deploy/ativo.sh back) 2>&1 | grep -iE "error|exception|fatal" | tail -30
```
E no navegador (Chrome do usuário): login e o fluxo que a mudança tocou.

## Passo 5 — Deploy e conferência do front (pedir "sim")
```bash
sudo bash deploy/troca.sh front
docker exec <container-nginx> wget -qO- http://127.0.0.1:<porta-front>/api/health
docker logs --since 5m $(bash deploy/ativo.sh front) 2>&1 | tail -30
```
Testar no navegador as telas alteradas (recarregar com Ctrl+Shift+R).

## Passo 6 — Observar (10–15 min)
Logs do back e do front, erros 5xx, filas/disparos rodando, WhatsApp conectado.
Sinais de volta imediata: erro 5xx repetido, login quebrado, tela essencial em branco,
workers parados, envio duplicado.

## Volta (rollback) — pedir "sim"
```bash
sudo bash deploy/volta.sh back     # ou front; volta para a versão anterior em segundos
```
- Desfaz o **código**, não o banco. Se a migration quebrou dado, a saída é o backup em
  `<pasta-do-app>/backups/pre-troca-*.dump` — **não restaurar sem plano escrito e OK
  explícito**: restaurar apaga o que entrou depois.
- Só existe uma volta por troca (não há "volta da volta"; para reaplicar, `troca.sh`).

## Passo 7 — Depois
- Registrar no DEVFLOW / avisar o time; arquivar a mudança OpenSpec (`openspec-archive-change`).
- Salvar/atualizar a memória `vps-acesso` com o que aprendemos.
- Resumo ao usuário: SHAs no ar, cor, backup gerado, o que foi testado, pendências.
