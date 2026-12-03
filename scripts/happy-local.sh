#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
runtime="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin"
if [[ -x "$runtime/node" ]]; then export PATH="$runtime:$PATH"; fi
for candidate in "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS" "/Applications/Codex.app/Contents/Resources"; do
  if [[ -x "$candidate/codex" ]]; then export PATH="$candidate:$PATH"; break; fi
done
major="$(node -p 'process.versions.node.split(".")[0]')"
if (( major < 24 )); then
  printf '%s\n' 'Happy requires Node 24 for this installation. Activate Node 24 and retry.' >&2
  exit 1
fi
cd "$root"
case "${1:-start}" in
  pair) exec happy auth login ;;
  status) exec happy auth status ;;
  login) exec codex login ;;
  start) exec happy codex ;;
  ollama) exec env OLLAMA_HOST=127.0.0.1:11434 ollama serve ;;
  *) printf '%s\n' 'Usage: bash scripts/happy-local.sh [login|pair|status|start|ollama]' >&2; exit 2 ;;
esac
