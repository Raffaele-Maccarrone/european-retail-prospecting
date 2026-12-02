#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ ! -f .env || ! -x .venv/bin/python ]]; then
  printf 'Use the installed project folder with its existing .env and .venv. For a fresh install: bash install.sh\n'; exit 1
fi
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate
printf '\nUpgrade complete. Run bash start.sh and refresh the browser with Ctrl+Shift+R.\n'
