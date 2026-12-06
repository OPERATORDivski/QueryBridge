"""Parse a question, build SQL, and fetch read-only results."""

import sqlite3
from contextlib import closing
from time import perf_counter

from src.database import DATABASE_PATH, connect_read_only
from src.nlp_processor import process_query
from src.retail import RETAIL_PATH
from src.retail_nlp import process_retail_query
from src.sql_generator import generate_sql


class QueryExecutionError(RuntimeError):
    """A generated query could not be completed against the database."""


DATABASES = {"employees": DATABASE_PATH, "retail": RETAIL_PATH}


def build_query(question, db_path=None, *, dataset="employees"):
    """Parse and generate SQL for the selected dataset."""
    if not isinstance(dataset, str) or dataset not in DATABASES:
        raise ValueError("Select the employees or retail dataset.")
    if dataset == "retail":
        request = process_retail_query(question, db_path or RETAIL_PATH)
    else:
        request = process_query(question)
    return generate_sql(request)


def run_query(question, db_path=None, *, dataset="employees"):
    """Return query metadata and rows, or raise an error with a clear message."""
    try:
        sql, parameters = build_query(question, db_path, dataset=dataset)
        db_path = db_path if db_path is not None else DATABASES[dataset]
        with closing(connect_read_only(db_path)) as connection:
            start = perf_counter()
            cursor = connection.execute(sql, parameters)
            rows = cursor.fetchall()
            execution_time_ms = (perf_counter() - start) * 1000
            columns = [description[0] for description in cursor.description]
    except (sqlite3.Error, UnicodeError) as error:
        label = "employee" if dataset == "employees" else "retail"
        raise QueryExecutionError(f"Could not read the {label} database: {error}") from error

    return {
        "sql": sql,
        "parameters": parameters,
        "columns": columns,
        "rows": rows,
        "record_count": len(rows),
        "execution_time_ms": execution_time_ms,
    }
