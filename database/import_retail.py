"""Convert the UCI Online Retail workbook to a deployable SQLite database."""

import argparse
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from tempfile import mkstemp


ROOT = Path(__file__).resolve().parents[1]
HEADERS = (
    "InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate",
    "UnitPrice", "CustomerID", "Country",
)
BATCH_SIZE = 5_000


def convert_row(row):
    """Convert identifiers and timestamps while retaining every transaction."""
    invoice, stock, description, quantity, date, price, customer, country = row
    if invoice is None or stock is None:
        raise ValueError("Missing required invoice number or stock code.")
    if not isinstance(date, datetime):
        raise ValueError(f"Expected an Excel date and time, received {date!r}.")
    return (
        str(invoice), str(stock), description, quantity, date.isoformat(timespec="seconds"),
        price, str(customer) if customer is not None else None, country,
    )


def import_retail(workbook_path, output_path):
    """Import the workbook in batches and replace the output only on success."""
    from openpyxl import load_workbook

    output_path = Path(output_path).resolve()
    if Path(workbook_path).resolve() == output_path:
        raise ValueError("The workbook and database must have different paths.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    staged_db = None
    try:
        rows = workbook["Online Retail"].values
        if next(rows, None) != HEADERS:
            raise ValueError("The Online Retail sheet does not have the expected eight columns.")
        # A sibling file lets the published DB inherit the destination ACL on Windows.
        handle, staged_path = mkstemp(suffix=".tmp", dir=output_path.parent)
        staged_db = Path(staged_path)
        os.close(handle)
        with closing(sqlite3.connect(staged_db)) as connection, connection:
            connection.execute("""
                CREATE TABLE retail_transactions (
                    invoice_no TEXT NOT NULL,
                    stock_code TEXT NOT NULL,
                    description TEXT,
                    quantity INTEGER NOT NULL,
                    invoice_date TEXT NOT NULL,
                    unit_price REAL NOT NULL,
                    customer_id TEXT,
                    country TEXT NOT NULL
                )
            """)
            insert = "INSERT INTO retail_transactions VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
            batch = []
            for row_number, row in enumerate(rows, start=2):
                try:
                    batch.append(convert_row(row))
                except ValueError as error:
                    raise ValueError(f"Workbook row {row_number}: {error}") from error
                if len(batch) == BATCH_SIZE:
                    connection.executemany(insert, batch)
                    batch.clear()
            connection.executemany(insert, batch)
            for column in ("country", "quantity", "unit_price"):
                connection.execute(
                    f"CREATE INDEX idx_retail_{column} ON retail_transactions({column})"
                )
            connection.execute("ANALYZE")
            count = connection.execute("SELECT COUNT(*) FROM retail_transactions").fetchone()[0]
            if count == 0:
                raise ValueError("No transactions were found in the workbook.")
        staged_db.replace(output_path)
    finally:
        workbook.close()
        if staged_db is not None:
            staged_db.unlink(missing_ok=True)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, default=ROOT / "data" / "Online Retail.xlsx")
    parser.add_argument("--output", type=Path, default=ROOT / "database" / "retail.db")
    args = parser.parse_args()
    count = import_retail(args.workbook, args.output)
    print(f"Imported {count:,} transaction rows into {args.output.name}.")


if __name__ == "__main__":
    main()
