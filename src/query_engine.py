"""Public query API for the employee and Online Retail datasets."""

from src.database import DATABASE_PATH
from src.nlp_processor import process_query
from src.query_execution import QueryExecutionError, execute_query
from src.retail_engine import build_retail_query, run_retail_query
from src.retail import RETAIL_PATH
from src.sql_generator import generate_sql


def build_employee_query(question, _db_path):
    return generate_sql(process_query(question))


def build_query(question, db_path=None, *, dataset="employees"):
    """Parse and generate SQL for the selected dataset."""
    if dataset == "retail":
        return build_retail_query(question, RETAIL_PATH if db_path is None else db_path)
    if dataset == "employees":
        return build_employee_query(question, db_path)
    raise ValueError("Select the employees or retail dataset.")


def run_query(question, db_path=None, *, dataset="employees"):
    """Return query metadata and rows, or raise an error with a clear message."""
    if dataset == "retail":
        return run_retail_query(question, RETAIL_PATH if db_path is None else db_path)
    if dataset == "employees":
        return execute_query(
            question, DATABASE_PATH if db_path is None else db_path, build_employee_query, "employee",
        )
    raise ValueError("Select the employees or retail dataset.")
