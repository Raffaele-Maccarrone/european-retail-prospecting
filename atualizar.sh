#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -f .env || ! -x .venv/bin/python ]]; then
  printf 'Use a pasta do projeto instalado, com .env e .venv existentes. Para instalar do zero: bash instalar.sh\n'; exit 1
fi
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate
printf '\nAtualização concluída. Execute bash iniciar.sh e recarregue o navegador com Ctrl+Shift+R.\n'
