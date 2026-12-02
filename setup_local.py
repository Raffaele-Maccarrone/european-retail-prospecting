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
    print(".env já existe: mantido sem alterações.")
else:
    print("Configure a conexão com o PostgreSQL local (o valor digitado fica oculto).")
    print("Formato: postgresql://prospecting:SUA_SENHA@127.0.0.1:5432/prospecting")
    url = os.environ.get("DATABASE_URL") or getpass("DATABASE_URL: ").strip()
    if not url.startswith(("postgresql://", "postgres://")):
        raise SystemExit("Informe a URL do PostgreSQL. Nenhum arquivo foi alterado.")
    if any(c in url for c in ["\n", "\r", "'"]):
        raise SystemExit("Codifique os caracteres especiais da senha na URL.")
    with path.open("x") as f:
        f.write(
            f"SECRET_KEY={secrets.token_urlsafe(48)}\nDEBUG=False\nDATABASE_URL='{url}'\nGEOAPIFY_API_KEY=\n"
        )
    os.chmod(path, 0o600)
    print("Configuração local criada. Continue com as migrações.")
