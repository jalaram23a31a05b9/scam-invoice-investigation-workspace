"""Create local Docker Compose settings. No credentials are printed."""

import os
import secrets
import sys
from pathlib import Path

path = Path(__file__).resolve().parents[1] / ".env"
if path.exists():
    print("Keeping the existing .env and encryption key.")
    raise SystemExit(0)
settings = {
    "POSTGRES_PASSWORD": secrets.token_urlsafe(32),
    "APP_PASSWORD": secrets.token_urlsafe(32),
    "SECRET_KEY": secrets.token_urlsafe(48),
    "DATA_KEY": secrets.token_urlsafe(32),
    "LLM_MODEL": "qwen2.5:1.5b",
    "LLM_URL": "http://ollama:11434" if "--ai" in sys.argv else "",
}
with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as file:
    for name, value in settings.items():
        file.write(f"{name}={value}\n")
print("Created private Compose settings. Back up the encryption key securely.")
