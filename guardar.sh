#!/usr/bin/env bash
# Guarda en el repositorio lo que haya cambiado. Si no hay cambios, no hace nada.
set -euo pipefail
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add datos publico
git diff --cached --quiet && exit 0
git commit -m "$1"
git pull --rebase origin main
git push origin HEAD:main
