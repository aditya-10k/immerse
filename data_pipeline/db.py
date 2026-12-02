"""PostgreSQL connection and migration runner for Immerse."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
import psycopg
from psycopg.rows import dict_row

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

MIGRATIONS_DIR = ROOT_DIR / "migrations"


def get_database_url() -> str:
    return os.getenv(
        "DATABASE_URL",
        "postgresql://immerse:immerse_dev_pw@localhost:5434/immerse",
    )


def get_conn() -> psycopg.Connection:
    return psycopg.connect(get_database_url(), row_factory=dict_row)


def apply_migrations() -> list[str]:
    """Idempotently apply pending .sql migrations in migrations/."""
    applied_now: list[str] = []
    sql_files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            conn.commit()
            existing = {
                r["version"]
                for r in cur.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for path in sql_files:
                version = path.stem
                if version in existing:
                    continue
                cur.execute(path.read_text(encoding="utf-8"))
                cur.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s) ON CONFLICT DO NOTHING",
                    (version,),
                )
                conn.commit()
                applied_now.append(version)
    return applied_now
