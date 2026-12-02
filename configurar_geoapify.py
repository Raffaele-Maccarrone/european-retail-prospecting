#!/usr/bin/env python3
"""Store a Geoapify key without exposing it or changing other local configuration."""

import os
from getpass import getpass
from pathlib import Path

from dotenv import set_key

if __name__ == "__main__":
    path = Path(__file__).resolve().parent / ".env"
    if not path.is_file():
        raise SystemExit("Execute instalar.sh primeiro para criar o .env.")
    key = getpass("Cole a chave Geoapify (entrada oculta): ").strip()
    if not key or not key.isascii() or not key.isalnum():
        raise SystemExit(
            "Chave inválida. Copie apenas a chave, sem URL ou espaços. Nenhuma alteração feita."
        )
    set_key(str(path), "GEOAPIFY_API_KEY", key, quote_mode="always")
    os.chmod(path, 0o600)
    print("Chave salva. Reinicie o programa com bash iniciar.sh.")
