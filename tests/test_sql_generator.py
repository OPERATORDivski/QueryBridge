"""Check the SQL generator independently of NLP and SQLite."""

import unittest

from src.nlp_processor import process_query
from src.sql_generator import generate_sql


class SQLGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.request = process_query("Show all employees")

    def test_select_all_and_specific_columns(self):
        self.assertEqual(generate_sql(self.request), ("SELECT * FROM employees", ()))
        self.request["requested_columns"] = ["name", "salary"]
        self.assertEqual(generate_sql(self.request), ("SELECT name, salary FROM employees", ()))

    def test_supported_filters(self):
        cases = [
            ("salary", ">", 50_000),
            ("salary", "<", 100_000),
            ("age", ">=", 40),
            ("age", "<=", 25),
            ("age", "=", 30),
            ("department", "=", "IT"),
            ("city", "=", "Pune"),
        ]
        for column, operator, value in cases:
            with self.subTest(column=column, operator=operator):
                request = dict(self.request, condition_column=column, operator=operator, value=value)
                self.assertEqual(
                    generate_sql(request), (f"SELECT * FROM employees WHERE {column} {operator} ?", (value,))
                )

    def test_rejects_invalid_projection_columns(self):
        for columns in ([], "name", ["unknown"], ["*", "name"], ["name", "name"], [42], [[]]):
            with self.subTest(columns=columns):
                with self.assertRaisesRegex(ValueError, "columns"):
                    generate_sql(dict(self.request, requested_columns=columns))

    def test_rejects_invalid_condition_columns_and_operators(self):
        cases = [
            ("name", "=", "Aditi", "Filters are supported"),
            (["age"], "=", 40, "Filters are supported"),
            ("age", "!=", 40, "Unsupported comparison"),
            ("city", ">", "Pune", "Unsupported comparison"),
            ("salary", [">"], 50_000, "Unsupported comparison"),
            ("salary", None, 50_000, "Unsupported comparison"),
        ]
        for column, operator, value, message in cases:
            with self.subTest(column=column, operator=operator):
                with self.assertRaisesRegex(ValueError, message):
                    generate_sql(dict(self.request, condition_column=column, operator=operator, value=value))

    def test_rejects_invalid_request_and_value_types(self):
        for request in (None, {}, dict(self.request, order_by="name")):
            with self.subTest(request=request):
                with self.assertRaisesRegex(ValueError, "six fields"):
                    generate_sql(request)

        cases = [
            ("age", True), ("age", "30"), ("age", 30.5), ("age", None),
            ("salary", 2**63), ("salary", -(2**63) - 1), ("city", 10), ("city", " "),
        ]
        for column, value in cases:
            with self.subTest(column=column, value=value):
                with self.assertRaisesRegex(ValueError, "requires"):
                    generate_sql(dict(self.request, condition_column=column, operator="=", value=value))

    def test_rejects_operations_and_other_tables(self):
        for intent in ("insert", "update", "delete", "drop", "create", None):
            with self.subTest(intent=intent):
                with self.assertRaisesRegex(ValueError, "Only retrieval"):
                    generate_sql(dict(self.request, intent=intent))
        with self.assertRaisesRegex(ValueError, "Only the employees table"):
            generate_sql(dict(self.request, table="sqlite_schema"))

    def test_rejects_sql_syntax_in_identifiers_and_operators(self):
        cases = [
            {"table": "employees; SELECT 1"},
            {"requested_columns": ["name, salary"]},
            {"condition_column": "age + 1"},
            {"operator": "= 1 OR 1 ="},
        ]
        request = dict(self.request, condition_column="age", operator="=", value=30)
        for changes in cases:
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    generate_sql(dict(request, **changes))

    def test_keeps_sql_like_text_in_bound_value(self):
        value = "Pune' OR 'x' = 'x"
        request = dict(self.request, condition_column="city", operator="=", value=value)
        self.assertEqual(generate_sql(request), ("SELECT * FROM employees WHERE city = ?", (value,)))
