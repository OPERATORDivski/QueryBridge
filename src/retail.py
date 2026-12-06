"""Read-only metadata and bounded previews of the Online Retail dataset."""

from contextlib import closing
from pathlib import Path

from src.database import connect_read_only


RETAIL_PATH = Path(__file__).resolve().parents[1] / "database" / "retail.db"
PREVIEW_LIMIT = 100


def get_retail_countries(db_path=RETAIL_PATH):
    """Read the small set of eligible country options from SQLite."""
    with closing(connect_read_only(db_path)) as connection:
        rows = connection.execute(
            "SELECT DISTINCT country FROM retail_transactions ORDER BY country"
        )
        return [country for (country,) in rows]


def preview_retail(country=None, minimum_quantity=None, maximum_unit_price=None, db_path=RETAIL_PATH):
    """Return up to 100 rows in import order with optional bound filters."""
    clauses = []
    parameters = []
    filters = (
        ("country = ?", country),
        ("quantity >= ?", minimum_quantity),
        ("unit_price <= ?", maximum_unit_price),
    )
    for clause, value in filters:
        if value is not None:
            clauses.append(clause)
            parameters.append(value)
    sql = "SELECT * FROM retail_transactions"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY rowid LIMIT ?"
    parameters.append(PREVIEW_LIMIT)
    with closing(connect_read_only(db_path)) as connection:
        cursor = connection.execute(sql, parameters)
        return [column[0] for column in cursor.description], cursor.fetchall()
