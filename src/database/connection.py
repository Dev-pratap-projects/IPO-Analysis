"""Create a SQLAlchemy engine for PostgreSQL.

Credentials come from environment variables (loaded from .env), never from code:
PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD.  Alternatively set DATABASE_URL (used by tests).
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.engine import URL


def get_engine():
    url = os.getenv("DATABASE_URL")
    if not url:
        missing = [k for k in ("PGDATABASE", "PGUSER", "PGPASSWORD") if not os.getenv(k)]
        if missing:
            raise RuntimeError(
                f"Missing {missing} in your .env file. Copy .env.example to .env and fill in the PostgreSQL details."
            )
        # URL.create escapes special characters in the password for us
        url = URL.create(
            "postgresql+psycopg2",
            username=os.environ["PGUSER"],
            password=os.environ["PGPASSWORD"],
            host=os.getenv("PGHOST", "localhost"),
            port=int(os.getenv("PGPORT", "5432")),
            database=os.environ["PGDATABASE"],
        )
    return create_engine(url)
