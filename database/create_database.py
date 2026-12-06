"""Create and populate the QueryBridge sample database."""

import random
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().with_name("company.db")
DEPARTMENTS = ("IT", "HR", "Finance", "Sales", "Marketing")
SALARY_RANGES = {
    "IT": (40_000, 150_000),
    "HR": (25_000, 100_000),
    "Finance": (35_000, 140_000),
    "Sales": (28_000, 120_000),
    "Marketing": (30_000, 125_000),
}
FIRST_NAMES = (
    "Aditi", "Arjun", "Diya", "Ishaan", "Kabir",
    "Kavya", "Meera", "Neha", "Rohan", "Vikram",
)
LAST_NAMES = (
    "Das", "Desai", "Gupta", "Iyer", "Joshi",
    "Kapoor", "Nair", "Patel", "Rao", "Sharma",
)
CITIES = ("Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune")
REFERENCE_DATE = date(2026, 12, 6)
RANDOM_SEED = 42


def generate_employees():
    """Return 100 fictional rows with stable IDs and balanced departments."""
    rng = random.Random(RANDOM_SEED)
    names = [f"{first} {last}" for first in FIRST_NAMES for last in LAST_NAMES]
    rng.shuffle(names)

    employees = []
    for employee_id, name in enumerate(names, start=1):
        department = DEPARTMENTS[(employee_id - 1) % len(DEPARTMENTS)]
        minimum, maximum = SALARY_RANGES[department]
        salary = rng.randint(minimum // 500, maximum // 500) * 500
        age = rng.randint(21, 60)
        city = rng.choice(CITIES)
        # Cap tenure at 12 years and keep the employee at least 18 when hired.
        max_tenure_days = min(12, age - 18) * 365
        joining_date = REFERENCE_DATE - timedelta(days=rng.randint(0, max_tenure_days))
        employees.append(
            (employee_id, name, department, salary, age, city, joining_date.isoformat())
        )
    return employees


def create_database(db_path=DATABASE_PATH):
    """Create the employees table and insert any missing sample records."""
    with closing(sqlite3.connect(db_path, autocommit=False)) as connection:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS employees (
                    employee_id INTEGER PRIMARY KEY,
                    name TEXT,
                    department TEXT,
                    salary INTEGER,
                    age INTEGER,
                    city TEXT,
                    joining_date TEXT
                )
            """)
            # Existing employee IDs are skipped, so a rerun preserves their rows.
            connection.executemany("""
                INSERT INTO employees (
                    employee_id, name, department, salary, age, city, joining_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(employee_id) DO NOTHING
            """, generate_employees())


if __name__ == "__main__":
    create_database()
    print(f"Sample database ready at {DATABASE_PATH}")
