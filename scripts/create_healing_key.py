"""
Creates the secret key that protects healing, and saves it for both servers:
.env (backend) and frontend/.env.local (frontend).

Run it once from anywhere:  python scripts/create_healing_key.py
Running it again keeps the existing key.
"""
import re
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [ROOT / ".env", ROOT / "frontend" / ".env.local"]
LINE = re.compile(r"^HEALING_API_KEY=(.*)$", re.MULTILINE)


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def main():
    if not FILES[0].exists():
        raise SystemExit("No .env file found. Copy .env.example to .env first.")

    found = LINE.search(read(FILES[0]))
    key = found.group(1).strip() if found else ""
    key = key or secrets.token_urlsafe(32)

    for path in FILES:
        text = read(path)
        line = f"HEALING_API_KEY={key}"

        if LINE.search(text):
            text = LINE.sub(line, text)
        else:
            if text and not text.endswith("\n"):
                text += "\n"
            text += line + "\n"

        path.write_text(text, encoding="utf-8")
        print(f"Saved in {path.relative_to(ROOT)}")

    print("Done. Restart the backend and the frontend.")


if __name__ == "__main__":
    main()
