"""Explicit natural-language query entry point for Online Retail."""

from src.query_execution import execute_query
from src.retail import RETAIL_PATH
from src.retail_nlp import process_retail_query
from src.sql_generator import generate_sql


def build_retail_query(question, db_path=RETAIL_PATH):
    """Build a scoped and capped retail SELECT."""
    return generate_sql(process_retail_query(question, db_path))


def run_retail_query(question, db_path=RETAIL_PATH):
    """Execute a retail question without relying on the employee entry point."""
    return execute_query(question, db_path, build_retail_query, "retail")
