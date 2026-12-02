#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -f .env || ! -x .venv/bin/python ]]; then
  printf 'Execute bash instalar.sh primeiro.\n'; exit 1
fi
printf 'Abra http://127.0.0.1:8000 no navegador. Ctrl+C encerra o programa.\n'
exec .venv/bin/python manage.py runserver 127.0.0.1:8000 --insecure --noreload
