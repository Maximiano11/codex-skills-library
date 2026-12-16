# Claude Code: fluxo de entrega pelo DEVFLOW

Skills, subagentes e hooks do Claude Code usados no dia a dia de um CRM
(NestJS + Prisma no back, Next + React no front) com demandas no DEVFLOW e deploy
azul/verde numa VPS. Ficam separados de `skills/local` porque são só do Claude Code
e não entram no instalador do Codex nem no `manifest.json`.

Nada aqui traz token, senha, endereço de servidor ou dado de cliente. Onde o original
tinha um dado interno, há um marcador como `<org>/<repo-back>`, `<pasta-do-app>`,
`<container-nginx>` ou `<porta-back>`: troque pelos valores do seu projeto.

## O fluxo de uma demanda (DEV-XXX)

Uma demanda só vai para revisão depois destes passos, nesta ordem:

1. **Testar e validar de verdade.** Rodar os testes dos arquivos afetados e, se houver
   tela, conferir no navegador. Ler o código não basta. Testes leves: só os afetados,
   um worker por vez (a skill `gerenciar-limite-de-uso` ajuda a dosar o trabalho caro).
2. **Revisar a qualidade do código** no diff da demanda (skill
   [`code-reviewer`](../skills/local/code-reviewer/SKILL.md) ou `/code-review`) e
   corrigir o que for real.
3. **Documentar em PDF**: problema, causa, o que mudou (arquivos), como foi testado,
   resultado da revisão e pendências, com prints quando a mudança aparece na tela
   (antes/depois) e a saída dos testes. Comprimir os prints: o envio aceita até ~3 MB.
   Usa a skill `pdf` da Anthropic (plugin `anthropic-skills`), que **não** está neste
   repositório: instale-a pelo próprio Claude.
4. **Mostrar o PDF à pessoa e anexar** com `enviar_documentacao` do MCP do DEVFLOW
   (conferir com `listar_documentacao`). O anexo não pode ser apagado nem trocado:
   confirmar o arquivo e a demanda antes de enviar.
5. Só então **`enviar_para_revisao`**, com o revisor indicado pela pessoa (mover a
   etapa não basta).

O hook [`devflow_exige_documentacao.py`](hooks/devflow_exige_documentacao.py) barra o
passo 5 (e `mover_demanda` para revisão ou concluídas) enquanto a demanda não tiver PDF.

Para subir para produção, depois da revisão:

- [`revisao-producao`](skills/revisao-producao/SKILL.md): revisão rigorosa,
  somente leitura, com os seis subagentes de [`agents/`](agents/) rodando em paralelo
  (correção, segurança, banco, deploy, gates e segunda leitura dos achados). Veredito
  APROVADA, REPROVADA ou INCOMPLETA.
- [`deploy-azul-verde`](skills/deploy-azul-verde/SKILL.md): deploy azul/verde passo a passo,
  com OK explícito a cada comando que muda produção. Exige a revisão APROVADA.

## O que tem aqui

| Item | Tipo | Para quê |
| --- | --- | --- |
| [`revisao-producao`](skills/revisao-producao/SKILL.md) | skill | Revisão para produção com checklist e modelo de relatório |
| [`deploy-azul-verde`](skills/deploy-azul-verde/SKILL.md) | skill | Deploy e volta (rollback) azul/verde na VPS |
| [`gerenciar-limite-de-uso`](skills/gerenciar-limite-de-uso/SKILL.md) | skill | Medir o limite de uso do Claude Code e dosar o trabalho |
| [`agents/`](agents/) | 6 subagentes | Especialistas usados pela revisão para produção |
| [`devflow_exige_documentacao.py`](hooks/devflow_exige_documentacao.py) | hook | Barra o envio para revisão sem PDF anexado |
| [`limite_de_uso.py`](hooks/limite_de_uso.py) | hook | Guarda a medição de uso e pede confirmação antes de trabalho caro |
| [`settings.hooks.example.json`](hooks/settings.hooks.example.json) | exemplo | Como ligar os dois hooks no `settings.json` |
| [`CLAUDE.devflow.md`](CLAUDE.devflow.md) | trecho | Regra do fluxo para colar no `~/.claude/CLAUDE.md` |

Skills deste repositório que o fluxo também usa: `software-engineering-governance`,
`code-reviewer`, `ui-ux-visual-auditor` e as do Engineering OS (`engineering-os`,
`implementation-standards`, `security-auditor`, `release-manager` etc.), todas em
[`skills/local`](../skills/local).

## Instalar

1. Skills e subagentes: `scripts/install-claude.sh` (na raiz) cria os links em
   `~/.claude/skills` e `~/.claude/agents`, inclusive os desta pasta.
2. Hooks: copie os dois `.py` para `~/.claude/hooks/` e junte o bloco `hooks` de
   [`settings.hooks.example.json`](hooks/settings.hooks.example.json) ao seu
   `~/.claude/settings.json` (sem apagar os hooks que já existem). Precisam de Python 3.10+.
3. Regra do fluxo: cole o conteúdo de [`CLAUDE.devflow.md`](CLAUDE.devflow.md) no seu
   `~/.claude/CLAUDE.md`.
4. MCP do DEVFLOW: configure o servidor `devflow` no Claude Code (endereço e token são
   seus). O hook lê esses dados do `~/.claude.json`; nada é copiado para cá.

Antes de usar as skills `revisao-producao` e `deploy-azul-verde` em outro projeto, troque os marcadores e confira
os caminhos, nomes de container, portas e scripts (`deploy/troca.sh`, `deploy/volta.sh`)
do seu servidor.
