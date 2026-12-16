## Entrega de demandas do DEVFLOW

Toda demanda do DEVFLOW (DEV-XXX) só vai para revisão depois destes passos, nesta ordem:

1. **Testar e validar de verdade**: rodar os testes dos arquivos afetados e, se houver
   tela, conferir no navegador. Não basta ler o código. Testes leves: só os afetados, 1 worker.
2. **Revisar a qualidade do código** no diff da demanda (skill `code-reviewer` ou `/code-review`)
   e corrigir o que for real.
3. **Documentar em PDF** (skill `anthropic-skills:pdf`): problema, causa, o que mudou (arquivos),
   como foi testado, resultado da revisão e pendências. Incluir prints quando a mudança
   aparecer na tela (antes/depois, estados) e a saída dos testes. Salvar numa pasta do
   projeto. Comprimir os prints: o envio pelo MCP aceita até ~3 MB.
4. **Mostrar o PDF ao usuário e anexar** com `enviar_documentacao` do MCP devflow (conferir
   com `listar_documentacao`). O anexo não pode ser apagado nem trocado: confirmar o arquivo
   e a demanda com o usuário antes de enviar.
5. Só então **`enviar_para_revisao`**, com o revisor que o usuário indicar (não basta mover a etapa).

Um hook em `~/.claude/settings.json` (`~/.claude/hooks/devflow_exige_documentacao.py`) bloqueia
`enviar_para_revisao` e `mover_demanda` para revisão ou concluídas quando a demanda não tem
documentação. Se o hook bloquear, cumprir os passos acima; não contornar.
