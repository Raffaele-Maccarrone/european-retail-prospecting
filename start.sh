#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -f .env || ! -x .venv/bin/python ]]; then
  printf 'Run bash install.sh first.\n'; exit 1
fi
printf 'Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.\n'
exec .venv/bin/python manage.py runserver 127.0.0.1:8000 --insecure --noreload
