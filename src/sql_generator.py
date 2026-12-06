"""Build parameterized SELECT statements from parsed requests."""

from math import isfinite

from src.retail import PREVIEW_LIMIT


SELECT_COLUMNS = {
    "employee_id", "name", "department", "salary", "age", "city", "joining_date",
}
NUMERIC_FILTERS = {"salary", "age"}
TEXT_FILTERS = {"department", "city"}
RETAIL_COLUMNS = {
    "invoice_no", "stock_code", "description", "quantity", "invoice_date",
    "unit_price", "customer_id", "country",
}
RETAIL_NUMERIC = {"quantity", "unit_price"}
RETAIL_TEXT = {"country", "invoice_no", "stock_code", "customer_id"}
NUMERIC_OPERATORS = {"=", "<", ">", "<=", ">="}
REQUEST_FIELDS = {
    "intent", "table", "requested_columns", "condition_column", "operator", "value",
}


def generate_sql(request):
    """Return (SQL, parameters) for a validated retrieval dictionary."""
    if not isinstance(request, dict) or request.keys() != REQUEST_FIELDS:
        raise ValueError("Expected the six fields of a parsed retrieval request.")
    if not isinstance(request["intent"], str) or request["intent"] != "retrieve":
        raise ValueError("Only retrieval operations are supported.")
    table = request["table"]
    if not isinstance(table, str) or table not in {"employees", "retail_transactions"}:
        raise ValueError("Only the employees table is supported in employee mode, and retail_transactions in retail mode.")
    retail = table == "retail_transactions"
    selectable = RETAIL_COLUMNS if retail else SELECT_COLUMNS
    numeric = RETAIL_NUMERIC if retail else NUMERIC_FILTERS
    categorical = RETAIL_TEXT if retail else TEXT_FILTERS

    columns = request["requested_columns"]
    if not isinstance(columns, list) or not columns:
        raise ValueError("Requested columns must be a non-empty list.")
    if columns != ["*"]:
        if any(not isinstance(column, str) or column not in selectable for column in columns):
            raise ValueError("Requested columns contain an unsupported column.")
        if len(set(columns)) != len(columns):
            raise ValueError("Requested columns must be unique.")

    sql = f"SELECT {', '.join(columns)} FROM {table}"
    suffix = " ORDER BY rowid LIMIT ?" if retail else ""
    limit_parameters = (PREVIEW_LIMIT,) if retail else ()
    column, operator, value = (request[key] for key in ("condition_column", "operator", "value"))
    if column is None and operator is None and value is None:
        return sql + suffix, limit_parameters

    if not isinstance(column, str) or column not in numeric | categorical:
        if retail:
            raise ValueError("Specify one supported retail filter column.")
        raise ValueError("Filters are supported for salary, age, department, and city.")
    allowed_operators = NUMERIC_OPERATORS if column in numeric else {"="}
    if not isinstance(operator, str) or operator not in allowed_operators:
        raise ValueError(f"Unsupported comparison operator for {column}.")

    if column == "unit_price":
        if type(value) is not float or not isfinite(value):
            raise ValueError("unit_price requires a finite numeric value.")
    elif column in numeric:
        # Python integers can exceed the range supported by SQLite bindings.
        if type(value) is not int or not -(2**63) <= value < 2**63:
            raise ValueError(f"{column} requires a whole number within SQLite's integer range.")
    elif not isinstance(value, str) or not value.strip():
        raise ValueError(f"{column} requires a non-empty text value.")

    # Only allowlisted identifiers and operators enter the SQL string.
    return f"{sql} WHERE {column} {operator} ?{suffix}", (value, *limit_parameters)
