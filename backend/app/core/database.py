from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.app.core.config import settings

# Cloud databases such as Supabase publish everything in the schema "public"
# through an API of their own. So there HealStack uses a schema of its own.
CLOUD_SCHEMA = "healstack"


def database_url() -> URL:
    if not settings.DATABASE_URL:
        return URL.create(
            "postgresql",
            username=settings.POSTGRES_USER,
            password=settings.POSTGRES_PASSWORD,
            host=settings.POSTGRES_SERVER,
            port=settings.POSTGRES_PORT,
            database=settings.POSTGRES_DB
        )

    # Some services still write postgres://, which SQLAlchemy does not know.
    url = make_url(
        settings.DATABASE_URL.strip().replace("postgres://", "postgresql://", 1)
    )
    # The connection goes over the internet, so never without encryption.
    if "sslmode" not in url.query:
        url = url.update_query_dict({"sslmode": "require"})
    return url


# The connection is tested before use, because cloud databases close idle ones.
# They also allow only a few connections at a time.
engine = create_engine(
    database_url(), pool_size=5, max_overflow=5, pool_pre_ping=True
)

if settings.DATABASE_URL:

    @event.listens_for(engine, "connect")
    def use_own_schema(connection, _):
        connection.autocommit = True
        with connection.cursor() as cursor:
            cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {CLOUD_SCHEMA}")
            cursor.execute(f"SET search_path TO {CLOUD_SCHEMA}")
        connection.autocommit = False


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
