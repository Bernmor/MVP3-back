import os
import time
import sys

import psycopg2
from urllib.parse import urlparse


def _resolve_conn_params() -> dict:
    """Resolve PostgreSQL connection parameters.

    Priority:
    1) DATABASE_URL (e.g. postgresql+psycopg2://user:pass@host:port/dbname)
    2) POSTGRES_* or DB_* environment variables
    3) Sensible local defaults
    """

    url = os.getenv("DATABASE_URL")
    if url:
        # Support URLs like postgresql://... or postgresql+psycopg2://...
        parsed = urlparse(url)
        # Some libraries may supply empty path or leading '/'
        dbname = (parsed.path or "").lstrip("/") or os.getenv("POSTGRES_DB", "mvp3_db")
        return {
            "host": parsed.hostname or os.getenv("POSTGRES_HOST", os.getenv("DB_HOST", "localhost")),
            "port": parsed.port or int(os.getenv("POSTGRES_PORT", os.getenv("DB_PORT", "5432"))),
            "dbname": dbname,
            "user": parsed.username or os.getenv("POSTGRES_USER", os.getenv("DB_USER", "postgres")),
            "password": parsed.password or os.getenv("POSTGRES_PASSWORD", os.getenv("DB_PASSWORD", "postgres")),
        }

    # Fall back to discrete env vars
    return {
        "host": os.getenv("POSTGRES_HOST", os.getenv("DB_HOST", "localhost")),
        "port": int(os.getenv("POSTGRES_PORT", os.getenv("DB_PORT", "5432"))),
        "dbname": os.getenv("POSTGRES_DB", os.getenv("DB_NAME", "mvp3_db")),
        "user": os.getenv("POSTGRES_USER", os.getenv("DB_USER", "postgres")),
        "password": os.getenv("POSTGRES_PASSWORD", os.getenv("DB_PASSWORD", "postgres")),
    }


def wait_for_postgres(max_wait_seconds: int = 60) -> None:
    params = _resolve_conn_params()

    start = time.time()
    attempt = 0
    while True:
        attempt += 1
        try:
            conn = psycopg2.connect(
                host=params["host"],
                port=params["port"],
                dbname=params["dbname"],
                user=params["user"],
                password=params["password"],
            )
            conn.close()
            print(
                f"PostgreSQL is ready on {params['host']}:{params['port']} (db='{params['dbname']}') after {attempt} attempts."
            )
            return
        except Exception as e:
            elapsed = time.time() - start
            if elapsed > max_wait_seconds:
                print(f"Timed out waiting for PostgreSQL: {e}", file=sys.stderr)
                sys.exit(1)
            print(
                f"Waiting for PostgreSQL ({params['host']}:{params['port']})... attempt {attempt}: {e}"
            )
            time.sleep(2)


if __name__ == "__main__":
    wait_for_postgres()
