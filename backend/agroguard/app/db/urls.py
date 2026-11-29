from sqlalchemy.engine import URL, make_url


def make_sync_database_url(database_url: str) -> str:
    """Return a psycopg sync PostgreSQL URL suitable for Alembic migrations."""
    url = make_url(database_url)
    if not url.drivername.startswith("postgres"):
        raise ValueError("AGROGUARD_DATABASE_URL must be a PostgreSQL connection URL")

    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


def make_async_database_url(database_url: str) -> URL:
    """Return an asyncpg PostgreSQL URL compatible with managed Postgres providers."""
    url = make_url(database_url)
    if not url.drivername.startswith("postgres"):
        raise ValueError("AGROGUARD_DATABASE_URL must be a PostgreSQL connection URL")

    query = dict(url.query)
    # Neon appends channel_binding=require, which asyncpg.connect() rejects.
    query.pop("channel_binding", None)
    sslmode = query.pop("sslmode", None)
    if sslmode and "ssl" not in query:
        query["ssl"] = sslmode

    return url.set(drivername="postgresql+asyncpg", query=query)
