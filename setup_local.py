#!/usr/bin/env python3
"""Create local configuration without replacing an existing .env."""

import os
import secrets
from getpass import getpass
from pathlib import Path

base = Path(__file__).resolve().parent
private = base / ".private"
private.mkdir(mode=0o700, exist_ok=True)
path = base / ".env"
if path.exists():
    print(".env already exists: left unchanged.")
else:
    print("Configure your local PostgreSQL connection (input is hidden).")
    print("Format: postgresql://prospecting:YOUR_PASSWORD@127.0.0.1:5432/prospecting")
    url = os.environ.get("DATABASE_URL") or getpass("DATABASE_URL: ").strip()
    if not url.startswith(("postgresql://", "postgres://")):
        raise SystemExit("Enter a PostgreSQL URL. No files were changed.")
    if any(c in url for c in ["\n", "\r", "'"]):
        raise SystemExit("URL-encode any special characters in the password.")
    with path.open("x") as f:
        f.write(
            f"SECRET_KEY={secrets.token_urlsafe(48)}\nDEBUG=False\nDATABASE_URL='{url}'\nGEOAPIFY_API_KEY=\n"
        )
    os.chmod(path, 0o600)
    print("Local configuration created. Continue with migrations.")
