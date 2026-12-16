---
name: gerenciar-limite-de-uso
description: "Consultar e administrar o limite de uso do Claude Code (janela de 5 horas, semanal, por modelo e contexto da sessão) e ajustar o ritmo do trabalho. Usar quando o usuário perguntar quanto resta do limite, se dá para terminar uma tarefa, pedir para economizar uso ou tokens, ou avisar que o limite está acabando; e antes de trabalho caro (workflow, vários subagentes, revisão ampla, auditoria para produção, tarefa longa). Não usar em perguntas rápidas nem para limites de API de outros sistemas."
---

# Gerenciar limite de uso

## Objetivo

Terminar o que importa antes de o limite acabar, sem parar no meio de algo
delicado e sem perder qualidade em silêncio.

## 1. Medir

- Chamar `mcp__ccd_session_mgmt__get_usage` (se estiver adiada, carregar com
  `ToolSearch`, query `select:mcp__ccd_session_mgmt__get_usage`).
- Ler: janela de 5 horas, semanal, semanal por modelo, créditos de uso extra e
  contexto da sessão. Converter o horário de reset para o horário local.
- Sem a ferramenta ou com status `unavailable`: dizer que não deu para medir e
  indicar o cartão de uso do app ou `/usage` no terminal. Nunca estimar um
  percentual. `not_applicable`: os limites de plano não valem para esta conta.
- Medir no começo de trabalho caro e entre etapas grandes, não a cada passo.

## 2. Decidir

Vale o limite mais apertado entre os que se aplicam ao modelo em uso. As faixas
são ponto de partida; considerar também quanto falta para o reset.

| Usado | Conduta |
|---|---|
| até 60% | Trabalhar normalmente. |
| 60 a 80% | Evitar desperdício: leituras dirigidas, sem subagente dispensável. |
| 80 a 90% | Avisar o usuário. Priorizar o essencial e combinar antes de começar trabalho caro. |
| acima de 90% | Não começar etapa grande. Fechar a atual em estado seguro e deixar o ponto de retomada. |

- Reset próximo: sugerir esperar por ele antes do trabalho caro.
- Semanal apertado: esperar o reset de 5 horas não resolve; dizer isso e ajudar
  a escolher o que cabe na semana.
- O contexto da sessão é outra coisa: cheio, pede compactar ou abrir sessão nova,
  mesmo com limite sobrando.

### Automação (hook)

`~/.claude/hooks/limite_de_uso.py`, ligado em `~/.claude/settings.json`:

- guarda cada resultado de `get_usage` e calcula o ritmo (uso projetado no reset);
- a cada pedido, informa o nível ou pede nova medição (30 min; 10 min se apertado);
- antes de Agent, Workflow ou start_session, exige medição recente; pergunta ao
  usuário no nível crítico e, para Workflow, também no nível atenção.

O nível do hook (normal, economia, atenção, crítico) já considera o ritmo e vale
sobre a tabela: 81% perto do reset pode ser só economia. Ele não identifica o
modelo em uso; conferir o limite semanal do modelo na medição. Se o hook
bloquear, medir e repetir; não contornar. Faixas e prazos ficam no topo do script.

## 3. Economizar

- Buscar com Grep/Glob e ler só o trecho necessário; não reler o que já foi lido.
- Limitar a saída de comandos (só falhas, últimas linhas).
- Fazer direto o que são poucas chamadas; subagente só quando evita trazer muito
  arquivo para o contexto.
- Assunto novo e independente: sugerir sessão nova.
- Modelo ou esforço menor para tarefa simples: propor e esperar a resposta. Não
  trocar por conta própria.

## 4. Parar em estado seguro

Antes de o limite acabar, deixar registrado na resposta: o que está pronto e
verificado, o que falta, arquivos alterados, próximo passo exato e horário do
reset. Commit só com pedido do usuário.

Não começar com pouco limite algo que não pode ficar pela metade: deploy,
migration, troca azul/verde, merge ou alteração em lote.

## Limites desta skill

- Economia não dispensa testes, revisão, PDF do DEVFLOW nem gates de produção.
  Se não couber, adiar e dizer o que ficou pendente; não pular calado.
- Não ativar créditos extras, comprar nem mudar plano: isso é do usuário.
- Retomada após o reset: se `autoContinueAtUsageLimit` estiver ligada em `settings.json`,
  o Claude Code retoma sozinho. Não criar outro agendamento. Ao retomar, conferir o estado antes
  de seguir; a retomada não autoriza deploy, merge, envio nem ação que exija confirmação.
- Ninguém mede em segundo plano: a medição acontece quando há pedido ou trabalho caro.

## Resposta

Curta, em português: percentual usado e reset de cada limite relevante, se a
tarefa cabe (deixando claro que é avaliação, não garantia) e a recomendação.
