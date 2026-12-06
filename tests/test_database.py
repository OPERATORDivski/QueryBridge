"""Check the sample database and its read-only access functions."""

import sqlite3
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from database.create_database import create_database
from src.database import connect_read_only, get_schema


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        # Each test gets its own database and leaves company.db untouched.
        project_root = Path(__file__).resolve().parents[1]
        temp_dir = self.enterContext(TemporaryDirectory(dir=project_root))
        self.db_path = Path(temp_dir) / "company.db"
        create_database(self.db_path)
        self.connection = self.enterContext(closing(connect_read_only(self.db_path)))

    def test_record_count(self):
        count, = self.connection.execute("SELECT COUNT(*) FROM employees").fetchone()
        self.assertEqual(count, 100)

    def test_schema(self):
        self.assertEqual(get_schema(self.db_path), {
            "employees": [
                ("employee_id", "INTEGER"),
                ("name", "TEXT"),
                ("department", "TEXT"),
                ("salary", "INTEGER"),
                ("age", "INTEGER"),
                ("city", "TEXT"),
                ("joining_date", "TEXT"),
            ]
        })
        primary_keys = self.connection.execute(
            "SELECT name FROM pragma_table_info('employees') WHERE pk > 0"
        ).fetchall()
        self.assertEqual(primary_keys, [("employee_id",)])

    def test_department_values(self):
        counts = self.connection.execute(
            "SELECT department, COUNT(*) FROM employees GROUP BY department"
        ).fetchall()
        self.assertEqual(dict(counts), {
            "IT": 20, "HR": 20, "Finance": 20, "Sales": 20, "Marketing": 20
        })

    def test_rerun_preserves_rows_without_duplicates(self):
        query = "SELECT * FROM employees ORDER BY employee_id"
        original_rows = self.connection.execute(query).fetchall()
        create_database(self.db_path)
        self.assertEqual(self.connection.execute(query).fetchall(), original_rows)

    def test_independent_databases_have_identical_rows(self):
        other_db = self.db_path.with_name("another.db")
        create_database(other_db)
        query = "SELECT * FROM employees ORDER BY employee_id"
        with closing(connect_read_only(other_db)) as other_connection:
            self.assertEqual(
                self.connection.execute(query).fetchall(),
                other_connection.execute(query).fetchall(),
            )

    def test_select_with_filter_and_order(self):
        salaries = self.connection.execute("""
            SELECT salary FROM employees
            WHERE department = ? AND salary >= ?
            ORDER BY salary DESC LIMIT 3
        """, ("IT", 50_000)).fetchall()
        self.assertEqual(len(salaries), 3)
        self.assertTrue(all(salary >= 50_000 for (salary,) in salaries))
        self.assertEqual(salaries, sorted(salaries, reverse=True))

    def test_salary_age_and_date_values(self):
        rows = self.connection.execute(
            "SELECT salary, age, joining_date FROM employees"
        ).fetchall()
        for salary, age, joining_date in rows:
            self.assertTrue(25_000 <= salary <= 150_000)
            self.assertTrue(21 <= age <= 60)
            self.assertEqual(date.fromisoformat(joining_date).isoformat(), joining_date)

    def test_read_only_connection_blocks_writes(self):
        with self.assertRaisesRegex(sqlite3.OperationalError, "readonly"):
            self.connection.execute("UPDATE employees SET salary = 50000")
