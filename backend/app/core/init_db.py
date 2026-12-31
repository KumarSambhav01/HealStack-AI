from pathlib import Path

from alembic import command
from alembic.config import Config

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def init_db():
    """
    Bring the database up to the latest migration.

    Safe to run on every start: it does nothing when already up to date.
    """
    command.upgrade(Config(str(ALEMBIC_INI)), "head")

    print("[DATABASE] Schema is up to date")


if __name__ == "__main__":
    init_db()
