"""Idempotent schema bootstrap for platforms without docker-entrypoint-initdb.d
(Railway, Render, bare VMs).

Checks whether the schema exists (campaigns table) and applies app/db/init.sql
if not. Safe to run on every deploy:

    python -m app.scripts.init_db && uvicorn app.main:app ...
"""
from pathlib import Path

import psycopg

from app.config import get_settings

INIT_SQL = Path(__file__).resolve().parent.parent / "db" / "init.sql"


def _psycopg_dsn(url: str) -> str:
    # psycopg.connect wants a libpq URL, not the SQLAlchemy dialect form
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def main() -> None:
    settings = get_settings()
    dsn = _psycopg_dsn(settings.sync_database_url)
    with psycopg.connect(dsn, autocommit=True) as conn:
        exists = conn.execute(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = 'campaigns'"
        ).fetchone()
        if exists:
            print("Schema already present, nothing to do")
            return
        conn.execute(INIT_SQL.read_text(encoding="utf-8"))
        print("Schema applied from app/db/init.sql")


if __name__ == "__main__":
    main()
