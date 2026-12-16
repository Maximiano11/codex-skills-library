"""Hook PreToolUse do Claude Code: trava do DEVFLOW.

Antes de `enviar_para_revisao` (ou de `mover_demanda` para uma etapa de
revisão ou de concluídas), confere no DEVFLOW se a demanda já tem
documentação em PDF anexada (`listar_documentacao`).

- Tem documentação: deixa seguir (sem saída).
- Não tem: nega a chamada e diz o que falta.
- Não deu para conferir (rede, token, resposta estranha): pergunta ao usuário.

O endereço e o token vêm da configuração do MCP `devflow` em ~/.claude.json,
nada é copiado para cá.
"""

import json
import os
import re
import sys
import unicodedata
import urllib.request

FERRAMENTA_REVISAO = "mcp__devflow__enviar_para_revisao"
FERRAMENTA_MOVER = "mcp__devflow__mover_demanda"


def sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    ).lower()


def responder(decisao: str, motivo: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decisao,
                    "permissionDecisionReason": motivo,
                }
            },
            ensure_ascii=True,  # acentos viram \u..., imune ao code page do Windows
        )
    )
    sys.exit(0)


def listar_documentacao(demanda: str) -> dict:
    config = json.load(open(os.path.expanduser("~/.claude.json"), encoding="utf-8"))
    servidor = config["mcpServers"]["devflow"]
    url = servidor["url"]
    cabecalhos_base = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        **servidor.get("headers", {}),
    }

    def chamar(corpo: dict, sessao: str | None = None):
        cabecalhos = dict(cabecalhos_base)
        if sessao:
            cabecalhos["mcp-session-id"] = sessao
        pedido = urllib.request.Request(url, json.dumps(corpo).encode(), cabecalhos)
        with urllib.request.urlopen(pedido, timeout=20) as resposta:
            texto = resposta.read().decode("utf-8")
            sessao_nova = resposta.headers.get("mcp-session-id")
        if texto.lstrip().startswith("event"):
            texto = texto.split("data:", 1)[1]
        return sessao_nova, json.loads(texto)

    sessao, _ = chamar(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "hook-devflow-documentacao", "version": "1"},
            },
        }
    )
    _, resultado = chamar(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "listar_documentacao", "arguments": {"demanda": demanda}},
        },
        sessao,
    )
    return resultado


def main() -> None:
    entrada = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    ferramenta = entrada.get("tool_name", "")
    argumentos = entrada.get("tool_input") or {}
    demanda = str(argumentos.get("identificador", "")).strip()

    if ferramenta == FERRAMENTA_MOVER:
        etapa = sem_acento(str(argumentos.get("etapa", "")))
        if "revis" not in etapa and "conclu" not in etapa:
            sys.exit(0)  # mover para outras etapas não precisa de documentação
    elif ferramenta != FERRAMENTA_REVISAO:
        sys.exit(0)

    if not demanda:
        responder("ask", "Trava do DEVFLOW: não achei o identificador da demanda para conferir a documentação.")

    try:
        resultado = listar_documentacao(demanda)
        conteudo = resultado.get("result", {})
        texto = " ".join(
            parte.get("text", "") for parte in conteudo.get("content", []) if isinstance(parte, dict)
        )
    except Exception as erro:  # rede, token, JSON: quem decide é o usuário
        responder(
            "ask",
            f"Trava do DEVFLOW: não consegui conferir se {demanda} tem documentação ({type(erro).__name__}). Confirme antes de seguir.",
        )

    if conteudo.get("isError"):
        responder("ask", f"Trava do DEVFLOW: o DEVFLOW respondeu com erro ao conferir {demanda}: {texto[:300]}")

    if "ainda não tem documentação" in texto:
        responder(
            "deny",
            f"Trava do DEVFLOW: {demanda} ainda não tem documentação em PDF anexada. "
            "Antes de enviar para revisão: testar e validar, revisar a qualidade do código, "
            "gerar o PDF (com prints quando couber), mostrar ao usuário e anexar com enviar_documentacao.",
        )

    quantos = re.search(r":\s*(\d+)\s+documenta", texto)
    if quantos and int(quantos.group(1)) > 0:
        sys.exit(0)  # tem documentação: segue o fluxo normal de permissão

    responder("ask", f"Trava do DEVFLOW: resposta inesperada ao conferir a documentação de {demanda}: {texto[:300]}")


if __name__ == "__main__":
    main()
