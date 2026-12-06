"""Build parameterized employee SELECT statements from parsed requests."""


SELECT_COLUMNS = {
    "employee_id", "name", "department", "salary", "age", "city", "joining_date",
}
NUMERIC_FILTERS = {"salary", "age"}
TEXT_FILTERS = {"department", "city"}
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
    if not isinstance(request["table"], str) or request["table"] != "employees":
        raise ValueError("Only the employees table is supported.")

    columns = request["requested_columns"]
    if not isinstance(columns, list) or not columns:
        raise ValueError("Requested columns must be a non-empty list.")
    if columns != ["*"]:
        if any(not isinstance(column, str) or column not in SELECT_COLUMNS for column in columns):
            raise ValueError("Requested columns contain an unsupported column.")
        if len(set(columns)) != len(columns):
            raise ValueError("Requested columns must be unique.")

    sql = f"SELECT {', '.join(columns)} FROM employees"
    column, operator, value = (request[key] for key in ("condition_column", "operator", "value"))
    if column is None and operator is None and value is None:
        return sql, ()

    if not isinstance(column, str) or column not in NUMERIC_FILTERS | TEXT_FILTERS:
        raise ValueError("Filters are supported for salary, age, department, and city.")
    allowed_operators = NUMERIC_OPERATORS if column in NUMERIC_FILTERS else {"="}
    if not isinstance(operator, str) or operator not in allowed_operators:
        raise ValueError(f"Unsupported comparison operator for {column}.")

    if column in NUMERIC_FILTERS:
        # Python integers can exceed the range supported by SQLite bindings.
        if type(value) is not int or not -(2**63) <= value < 2**63:
            raise ValueError(f"{column} requires a whole number within SQLite's integer range.")
    elif not isinstance(value, str) or not value.strip():
        raise ValueError(f"{column} requires a non-empty text value.")

    # Only allowlisted identifiers and operators enter the SQL string.
    return f"{sql} WHERE {column} {operator} ?", (value,)
