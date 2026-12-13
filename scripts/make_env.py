"""Writes a fresh random SECRET_KEY into .env (used by setup.bat)."""
import re
import secrets
from pathlib import Path

path = Path(__file__).resolve().parent.parent / ".env"
text = path.read_text(encoding="utf-8")
text = re.sub(r"^SECRET_KEY=.*$", f"SECRET_KEY={secrets.token_hex(32)}", text, flags=re.M)
path.write_text(text, encoding="utf-8")
print("SECRET_KEY written to .env")
