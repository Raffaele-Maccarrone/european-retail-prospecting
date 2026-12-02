#!/usr/bin/env python3
"""Store a Geoapify key without exposing it or changing other local configuration."""

import os
from getpass import getpass
from pathlib import Path

from dotenv import set_key

if __name__ == "__main__":
    path = Path(__file__).resolve().parent / ".env"
    if not path.is_file():
        raise SystemExit("Run install.sh first to create .env.")
    key = getpass("Paste your Geoapify key (hidden input): ").strip()
    if not key or not key.isascii() or not key.isalnum():
        raise SystemExit(
            "Invalid key. Paste only the key, without a URL or spaces. No changes were made."
        )
    set_key(str(path), "GEOAPIFY_API_KEY", key, quote_mode="always")
    os.chmod(path, 0o600)
    print("Key saved. Restart the application with bash start.sh.")
