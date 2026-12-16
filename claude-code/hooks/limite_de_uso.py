"""Hook do Claude Code: gerenciamento automático do limite de uso.

- PostToolUse de `get_usage`: guarda a última medição real do plano.
- UserPromptSubmit: informa a situação ao Claude ou pede nova medição.
- PreToolUse de trabalho caro (Agent, Workflow, start_session): exige medição
  recente e pede confirmação ao usuário quando o limite está apertado.

O hook não consulta o uso sozinho: só o Claude chama `get_usage`. Qualquer erro
aqui deixa o trabalho seguir. Regras: skill `gerenciar-limite-de-uso`.
"""

import json
import os
import sys
import time
from datetime import datetime

# --- Ajustes -----------------------------------------------------------------
ECONOMIA, ATENCAO, CRITICO = 60, 80, 90  # percentual usado
VALIDADE_MIN = 30  # idade máxima da medição, em minutos
VALIDADE_APERTADO_MIN = 10  # idem, com o limite em atenção ou crítico
AGENTES_LEVES = {"web-fetch", "claude-code-guide", "statusline-setup"}
# -----------------------------------------------------------------------------

ESTADO = os.environ.get("LIMITE_DE_USO_ESTADO") or os.path.expanduser(
    "~/.claude/hooks/estado/limite_de_uso.json"
)
FERRAMENTA_USO = "mcp__ccd_session_mgmt__get_usage"
NOMES = ["normal", "economia", "atenção", "crítico"]
CONDUTA = [
    "",
    "Economize: leituras dirigidas e nada de subagente dispensável.",
    "Avise o usuário, priorize o essencial e combine antes de trabalho caro.",
    "Avise o usuário, não comece etapa grande, feche a atual em estado seguro "
    "e registre o ponto de retomada.",
]


def ler_estado() -> dict:
    try:
        with open(ESTADO, encoding="utf-8") as arquivo:
            return json.load(arquivo)
    except (OSError, ValueError):
        return {}


def gravar_estado(estado: dict) -> None:
    os.makedirs(os.path.dirname(ESTADO), exist_ok=True)
    temporario = f"{ESTADO}.{os.getpid()}.tmp"
    with open(temporario, "w", encoding="utf-8") as arquivo:
        json.dump(estado, arquivo, ensure_ascii=False)
    os.replace(temporario, ESTADO)


def achar_plano(valor):
    """Acha o objeto `plan` na resposta, que pode vir como texto, lista ou dict."""
    if isinstance(valor, str):
        try:
            return achar_plano(json.loads(valor))
        except ValueError:
            return None
    if isinstance(valor, list):
        return next((p for p in map(achar_plano, valor) if p), None)
    if isinstance(valor, dict):
        plano = valor.get("plan")
        if isinstance(plano, dict) and "status" in plano:
            return plano
        return next((p for p in map(achar_plano, valor.values()) if p), None)
    return None


def avaliar(janela: dict, agora: float):
    """Devolve (nível, texto) da janela, ou None se ela já reiniciou."""
    usado = float(janela["percentUsed"])
    reset = datetime.fromisoformat(janela["resetsAt"].replace("Z", "+00:00"))
    falta = reset.timestamp() - agora
    if falta <= 0:
        return None
    duracao = 5 * 3600 if janela["label"].startswith("5-hour") else 7 * 86400
    decorrido = min(max(1 - falta / duracao, 0.1), 1)
    projecao = usado / decorrido  # uso no reset, mantido o ritmo médio

    nivel = sum(usado >= faixa for faixa in (ECONOMIA, ATENCAO, CRITICO))
    if nivel in (1, 2) and projecao <= 100:
        nivel -= 1  # alto, mas no ritmo: chega ao reset
    elif projecao > 120 and (nivel == 1 or (nivel == 0 and usado >= 40)):
        nivel += 1  # ainda baixo, mas gastando rápido demais

    quando = reset.astimezone().strftime("%d/%m %H:%M")
    ritmo = "cabe até o reset" if projecao <= 100 else "acaba antes do reset"
    texto = f"{janela['label']}: {usado:.0f}% usado, reset {quando}"
    if usado >= 40:
        texto += f" (no ritmo médio, {ritmo})"
    return nivel, texto


def situacao(estado: dict, agora: float):
    """Devolve (nível, resumo, medição_recente)."""
    nivel, textos = 0, []
    for janela in estado.get("janelas", []):
        avaliada = avaliar(janela, agora)
        if not avaliada:
            continue
        geral = janela["label"].startswith("5-hour") or "all models" in janela["label"]
        # O hook não sabe o modelo em uso: limite por modelo só entra como aviso.
        if geral:
            nivel = max(nivel, avaliada[0])
        if geral or avaliada[0] >= 2:
            textos.append(avaliada[1])
    validade = VALIDADE_APERTADO_MIN if nivel >= 2 else VALIDADE_MIN
    recente = agora - estado.get("medido_em", 0) <= validade * 60
    return nivel, "; ".join(textos), recente


def responder(evento: str, **campos) -> None:
    # ASCII: acentos viram \u..., imune ao code page do Windows
    print(json.dumps({"hookSpecificOutput": {"hookEventName": evento, **campos}}))


def guardar_medicao(entrada: dict, estado: dict, agora: float) -> None:
    plano = achar_plano(entrada.get("tool_response"))
    if not plano:
        return
    if plano["status"] == "unavailable":
        return  # mantém a última medição válida
    estado.update(
        medido_em=agora, aplicavel=plano["status"] == "ok", janelas=plano.get("windows", [])
    )
    gravar_estado(estado)


def ao_receber_pedido(estado: dict, agora: float) -> None:
    nivel, resumo, recente = situacao(estado, agora)
    if not recente:
        responder(
            "UserPromptSubmit",
            additionalContext=(
                "[Limite de uso] Sem medição recente. Se este pedido exigir trabalho com "
                f"várias etapas, chame {FERRAMENTA_USO} junto com as primeiras ferramentas "
                "e siga a skill gerenciar-limite-de-uso. Em pergunta rápida, ignore. "
                "Não comente este aviso com o usuário."
            ),
        )
    elif nivel:
        responder(
            "UserPromptSubmit",
            additionalContext=f"[Limite de uso] Nível {NOMES[nivel]}. {resumo}. {CONDUTA[nivel]}",
        )


def antes_de_trabalho_caro(entrada: dict, estado: dict, agora: float) -> None:
    ferramenta = entrada.get("tool_name", "")
    argumentos = entrada.get("tool_input") or {}
    if argumentos.get("subagent_type") in AGENTES_LEVES:
        return

    nivel, resumo, recente = situacao(estado, agora)
    if not recente:
        # Cobra uma vez por sessão e período; sem get_usage disponível, não trava.
        sessao = entrada.get("session_id", "")
        cobrancas = {
            s: t for s, t in estado.get("cobrancas", {}).items() if agora - t < VALIDADE_MIN * 60
        }
        if sessao in cobrancas:
            return
        cobrancas[sessao] = agora
        estado["cobrancas"] = cobrancas
        gravar_estado(estado)
        responder(
            "PreToolUse",
            permissionDecision="deny",
            permissionDecisionReason=(
                f"Limite de uso sem medição recente. Chame {FERRAMENTA_USO} e repita esta "
                "chamada. Se a ferramenta não existir aqui, apenas repita."
            ),
        )
        return

    if nivel == 3 or (nivel == 2 and ferramenta == "Workflow"):
        responder(
            "PreToolUse",
            permissionDecision="ask",
            permissionDecisionReason=(
                f"Limite de uso em nível {NOMES[nivel]}. {resumo}. "
                "Este trabalho gasta bastante: seguir mesmo assim?"
            ),
        )
    elif nivel == 2:
        responder(
            "PreToolUse",
            additionalContext=f"[Limite de uso] Nível atenção. {resumo}. {CONDUTA[2]}",
        )


def main() -> None:
    entrada = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    evento = entrada.get("hook_event_name")
    estado, agora = ler_estado(), time.time()

    if evento == "PostToolUse":
        guardar_medicao(entrada, estado, agora)
    elif estado.get("aplicavel") is False and situacao(estado, agora)[2]:
        return  # conta sem limites de plano
    elif evento == "UserPromptSubmit":
        ao_receber_pedido(estado, agora)
    elif evento == "PreToolUse":
        antes_de_trabalho_caro(entrada, estado, agora)


if __name__ == "__main__":
    try:
        main()
    except Exception as erro:  # economia de uso nunca pode travar o trabalho
        print(f"limite_de_uso: {type(erro).__name__}: {erro}", file=sys.stderr)
