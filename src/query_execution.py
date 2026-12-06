"""Shared read-only execution for employee and retail queries."""

import sqlite3
from contextlib import closing
from time import perf_counter

from src.database import connect_read_only


class QueryExecutionError(RuntimeError):
    """A query could not be completed against the selected database."""


def execute_query(question, db_path, build, label):
    """Build and execute a parameterized query, including database error handling."""
    try:
        sql, parameters = build(question, db_path)
        with closing(connect_read_only(db_path)) as connection:
            start = perf_counter()
            cursor = connection.execute(sql, parameters)
            rows = cursor.fetchall()
            execution_time_ms = (perf_counter() - start) * 1000
            columns = [description[0] for description in cursor.description]
    except (sqlite3.Error, UnicodeError) as error:
        raise QueryExecutionError(f"Could not read the {label} database: {error}") from error

    return {
        "sql": sql,
        "parameters": parameters,
        "columns": columns,
        "rows": rows,
        "record_count": len(rows),
        "execution_time_ms": execution_time_ms,
    }
