"""
Creates a HealStack account, or sets a new password for an existing one.

Run it in the project folder:  python scripts/create_user.py

For a site in the cloud:       python scripts/create_user.py --cloud
This asks for the address of the cloud database, and does not store it.
"""
import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# So that the backend and its .env file are found from anywhere.
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))


def main():
    from sqlalchemy.exc import OperationalError

    if "--cloud" in sys.argv[1:]:
        print("The address stays invisible while you paste it.")
        address = getpass.getpass("Database address (postgresql://...): ")
        if not address.strip().startswith("postgres"):
            raise SystemExit("This is not a database address.")
        os.environ["DATABASE_URL"] = address.strip()

    from backend.app.core.database import SessionLocal
    from backend.app.core.init_db import init_db
    from backend.app.services.auth_service import (
        MIN_PASSWORD_LENGTH,
        save_user
    )

    try:
        init_db()
    except OperationalError as e:
        # The second line would repeat the whole text of the command.
        reason = str(e.orig).strip().splitlines()[0]
        raise SystemExit(f"The database can't be reached: {reason}")

    username = input("User name: ")
    print("The password stays invisible while you type.")
    password = getpass.getpass(
        f"Password (at least {MIN_PASSWORD_LENGTH} characters): "
    )

    if password != getpass.getpass("Same password again: "):
        raise SystemExit("The passwords are not the same. Nothing was saved.")

    try:
        with SessionLocal() as db:
            is_new = save_user(db, username, password)
    except ValueError as e:
        raise SystemExit(f"{e} Nothing was saved.")

    print("Account created." if is_new else "New password saved.")


if __name__ == "__main__":
    main()
