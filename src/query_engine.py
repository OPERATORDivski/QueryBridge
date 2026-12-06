"""Parse an employee question, build SQL, and fetch read-only results."""

import sqlite3
from contextlib import closing
from time import perf_counter

from src.database import DATABASE_PATH, connect_read_only
from src.nlp_processor import process_query
from src.sql_generator import generate_sql


class QueryExecutionError(RuntimeError):
    """A generated query could not be completed against the database."""


def run_query(question, db_path=DATABASE_PATH):
    """Return query metadata and rows, or raise an error with a clear message."""
    sql, parameters = generate_sql(process_query(question))

    try:
        with closing(connect_read_only(db_path)) as connection:
            start = perf_counter()
            cursor = connection.execute(sql, parameters)
            rows = cursor.fetchall()
            execution_time_ms = (perf_counter() - start) * 1000
            columns = [description[0] for description in cursor.description]
    except (sqlite3.Error, UnicodeError) as error:
        raise QueryExecutionError(f"Could not read the employee database: {error}") from error

    return {
        "sql": sql,
        "parameters": parameters,
        "columns": columns,
        "rows": rows,
        "record_count": len(rows),
        "execution_time_ms": execution_time_ms,
    }
