#!/usr/bin/env sh
# Instala no Claude Code, como symlinks (git pull atualiza):
#   - as skills de skills/local e de claude-code/skills em <destino>/skills
#   - os subagentes de claude-code/agents em <destino>/agents
# Uso: scripts/install-claude.sh [destino]   (padrão: ~/.claude)
# Hooks não são instalados aqui: veja claude-code/README.md.
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BASE=${1:-$HOME/.claude}
SKIP="migrate-to-codex"   # específica do Codex
mkdir -p "$BASE/skills" "$BASE/agents"

ligar() {  # ligar <origem> <destino>
  if [ -e "$2" ] && [ ! -L "$2" ]; then echo "pulando (já existe): $(basename "$2")"; return; fi
  ln -sfn "$1" "$2" && echo "ok: $(basename "$2")"
}

for d in "$ROOT"/skills/local/*/ "$ROOT"/claude-code/skills/*/; do
  [ -d "$d" ] || continue
  n=$(basename "$d")
  case " $SKIP " in *" $n "*) continue;; esac
  ligar "${d%/}" "$BASE/skills/$n"
done

for a in "$ROOT"/claude-code/agents/*.md; do
  [ -f "$a" ] || continue
  ligar "$a" "$BASE/agents/$(basename "$a")"
done
