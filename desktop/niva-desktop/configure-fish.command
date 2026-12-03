#!/bin/zsh
root="$(cd "$(dirname "$0")/../.." && pwd)"
"$root/backend/.venv/bin/python" "$root/scripts/configure-fish.py"
printf '\nPress Enter to close.\n'
read -r
