#!/bin/zsh
set -eu

# Resolve the backend relative to this launcher, including paths with spaces.
cd -- "${0:A:h}/backend"
exec uv run uvicorn app.main:app --reload "$@"
