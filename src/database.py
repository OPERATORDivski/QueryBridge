"""Read-only access to the QueryBridge SQLite database."""

import sqlite3
from contextlib import closing
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parents[1] / "database" / "company.db"


def connect_read_only(db_path=DATABASE_PATH):
    """Open an existing database for reads only. The caller closes it."""
    database_uri = Path(db_path).resolve().as_uri()
    return sqlite3.connect(f"{database_uri}?mode=ro", uri=True)


def get_schema(db_path=DATABASE_PATH):
    """Return table names mapped to lists of column names and SQLite types."""
    with closing(connect_read_only(db_path)) as connection:
        tables = connection.execute("""
            SELECT name FROM sqlite_schema
            WHERE type = 'table' AND substr(name, 1, 7) <> 'sqlite_'
            ORDER BY name
        """)
        return {
            table_name: connection.execute(
                'SELECT name, type FROM pragma_table_info(?) ORDER BY cid',
                (table_name,),
            ).fetchall()
            for (table_name,) in tables
        }
