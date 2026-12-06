"""Compare end-to-end results against independent, hand-written queries."""

import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from src.database import connect_read_only
from src.query_engine import QueryExecutionError, run_query
from src.sql_generator import generate_sql


class QueryEngineTests(unittest.TestCase):
    def test_natural_language_results_match_manual_sql(self):
        cases = [
            ("List all staff", "SELECT * FROM employees"),
            ("Show employee ID and joining date", "SELECT employee_id, joining_date FROM employees"),
            ("Show names and pay for workers where earnings at least INR 100,000",
             "SELECT name, salary FROM employees WHERE 100000 <= salary"),
            ("Which staff are under 30 years old?", "SELECT * FROM employees WHERE 30 > age"),
            ("Show employee names in HR", "SELECT name FROM employees WHERE department = 'HR'"),
            ("List employees where location is Pune", "SELECT * FROM employees WHERE city = 'Pune'"),
        ]
        with closing(connect_read_only()) as connection:
            for question, manual_sql in cases:
                with self.subTest(question=question):
                    result = run_query(question)
                    cursor = connection.execute(manual_sql)
                    expected = cursor.fetchall()
                    self.assertGreater(len(expected), 0)
                    self.assertCountEqual(result["rows"], expected)
                    self.assertEqual(result["columns"], [column[0] for column in cursor.description])
                    self.assertEqual(result["record_count"], len(expected))
                    self.assertGreaterEqual(result["execution_time_ms"], 0)

    def test_returns_sql_parameters_and_known_count(self):
        result = run_query("Show employees in HR")
        self.assertEqual(result["sql"], "SELECT * FROM employees WHERE department = ?")
        self.assertEqual(result["parameters"], ("HR",))
        self.assertEqual(result["record_count"], 20)

    def test_empty_result_keeps_column_metadata(self):
        result = run_query("Show name and salary of staff where salary above 150000")
        with closing(connect_read_only()) as connection:
            expected = connection.execute(
                "SELECT name, salary FROM employees WHERE salary > 150000"
            ).fetchall()
        self.assertEqual(result["rows"], expected)
        self.assertEqual(result["columns"], ["name", "salary"])
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["record_count"], 0)

    def test_rejects_unsupported_and_invalid_questions(self):
        for question in ("Delete employees", "Show average salary", "Show employees where age > 30 and salary > 90000", None):
            with self.subTest(question=question):
                with self.assertRaises(ValueError):
                    run_query(question)

    def test_blocks_sql_like_questions_and_treats_bound_text_as_literal(self):
        with self.assertRaises(ValueError):
            run_query("Show employees in Pune; SELECT 1")
        sql, parameters = generate_sql({
            "intent": "retrieve", "table": "employees", "requested_columns": ["name"],
            "condition_column": "city", "operator": "=", "value": "Pune' OR 'x' = 'x",
        })
        with closing(connect_read_only()) as connection:
            self.assertEqual(connection.execute(sql, parameters).fetchall(), [])
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM employees").fetchone(), (100,))

    def test_missing_database_produces_clear_error(self):
        project_root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory(dir=project_root) as temp_dir:
            missing_db = Path(temp_dir) / "missing.db"
            with self.assertRaisesRegex(QueryExecutionError, "Could not read the employee database"):
                run_query("List employees", missing_db)
            self.assertFalse(missing_db.exists())
