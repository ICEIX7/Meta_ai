#!/bin/zsh
root="$(cd "$(dirname "$0")/../.." && pwd)"
"$root/backend/.venv/bin/python" "$root/scripts/configure-cloud-text.py" --provider gemini --prompt-key --enable --user-data "$HOME/Library/Application Support/niva-desktop"
printf '\nPress Enter to close.\n'
read -r
