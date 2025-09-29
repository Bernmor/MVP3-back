import os

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, scoped_session

try:
    from sqlalchemy_utils import create_database, database_exists
except ImportError:
    create_database = None
    database_exists = None

try:
    from models.base import Base
except ImportError:
    Base = None


def _build_database_url() -> str:
    """
    Build the database URL from environment variables.
    Priority:
    1) Database URL (full SQLAlchemy URL)
    2) Compose from POSTGRES_* OR DB_* environment variables

    """
    url = os.getenv("DATABASE_URL")
    if url:
        return url

    user = os.getenv("POSTGRES_USER") or os.getenv("DB_USER") or "postgres"
    password = os.getenv("POSTGRES_PASSWORD") or os.getenv("DB_PASSWORD") or "postgres"
    host = os.getenv("POSTGRES_HOST") or os.getenv("DB_HOST") or "localhost"
    port = os.getenv("POSTGRES_PORT") or os.getenv("DB_PORT") or "5432"
    name = os.getenv("POSTGRES_DB") or os.getenv("DB_NAME") or "mvp3_db"
    driver = os.getenv("POSTGRES_DRIVER") or os.getenv("DB_DRIVER") or "psycopg2"

    # Build a proper SQLAlchemy URL for PostgreSQL
    # Examples: postgresql://..., postgresql+psycopg2://...
    dialect = "postgresql"
    scheme = f"{dialect}+{driver}" if driver else dialect
    return f"{scheme}://{user}:{password}@{host}:{port}/{name}"


db_url = _build_database_url()

engine = create_engine(db_url, echo=False, future=True, pool_pre_ping=True)

# Session factory and scoped session (one per thread/greenlet)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
Session = scoped_session(SessionLocal)


def _ensure_database_exists() -> None:
    """
    Ensure the database exists.
    """
    if database_exists is None or create_database is None:
        return
    if not database_exists(engine.url):
        create_database(engine.url)


_ensure_database_exists()

# Ensure model modules are imported so tables are registered before create_all
try:  # noqa: E722 - broad except to avoid import-time failures blocking app start
    import models.users  # noqa: F401
    import models.user_movies  # noqa: F401
    import models.purchases  # noqa: F401
    import models.user_stats  # noqa: F401
    import models.movie_notes  # noqa: F401
except Exception:
    pass

if Base is not None:
    Base.metadata.create_all(bind=engine)


def _ensure_password_column_size() -> None:
    """Ensure users.password column can store long password hashes.

    Werkzeug's generate_password_hash typically produces strings > 140 chars.
    If the column is smaller than 200, widen to VARCHAR(255).
    """
    try:
        with engine.begin() as conn:
            res = conn.execute(
                text(
                    """
                    SELECT character_maximum_length
                    FROM information_schema.columns
                    WHERE table_name = 'users' AND column_name = 'password'
                    """
                )
            ).fetchone()
            if res is not None:
                max_len = res[0]
                if max_len is not None and max_len < 200:
                    conn.execute(text("ALTER TABLE users ALTER COLUMN password TYPE VARCHAR(255)"))
    except Exception:
        # Best-effort; ignore if table doesn't exist yet
        pass


_ensure_password_column_size()


def _migrate_user_movies_metadata_columns() -> None:
    """Add title/poster_path/release_date columns to user_movies if missing."""
    try:
        with engine.begin() as conn:
            # Check existing columns
            cols = conn.execute(
                text(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_name='user_movies'
                    """
                )
            ).fetchall()
            existing = {c[0] for c in cols}
            if "title" not in existing:
                conn.execute(text("ALTER TABLE user_movies ADD COLUMN IF NOT EXISTS title VARCHAR(200)"))
            if "poster_path" not in existing:
                conn.execute(text("ALTER TABLE user_movies ADD COLUMN IF NOT EXISTS poster_path VARCHAR(200)"))
            if "release_date" not in existing:
                conn.execute(text("ALTER TABLE user_movies ADD COLUMN IF NOT EXISTS release_date VARCHAR(20)"))
            if "genres" not in existing:
                conn.execute(text("ALTER TABLE user_movies ADD COLUMN IF NOT EXISTS genres VARCHAR(2000)"))
    except Exception:
        # Best-effort migration to avoid blocking app startup
        pass


_migrate_user_movies_metadata_columns()
