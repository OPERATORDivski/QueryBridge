"""Exercise the Streamlit interface with the sample SQLite database."""

import sqlite3
import unittest
from contextlib import closing
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import streamlit as st
from pandas.testing import assert_frame_equal
from streamlit.testing.v1 import AppTest

from src.database import connect_read_only


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class StreamlitAppTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP_PATH)).run()
        self.assertFalse(self.app.exception)

    def submit(self, question=None):
        if question is not None:
            self.app.text_input(key="question").set_value(question)
        submit_button = next(
            button for button in self.app.button if button.label == "Generate SQL and Execute"
        )
        submit_button.click().run()
        self.assertFalse(self.app.exception)

    def test_overview_shows_database_counts_and_schema(self):
        self.assertEqual(self.app.title[0].value, "QueryBridge")
        self.assertIn("read-only", self.app.success[0].value)
        metrics = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(metrics, {"Employees": "100", "Departments": "5"})
        self.assertIn("Database schema", [header.value for header in self.app.sidebar.header])
        self.assertIn("`employee_id` · INTEGER", [item.value for item in self.app.sidebar.markdown])

    def test_examples_match_manual_sql(self):
        cases = [
            ("Show all employees", "SELECT * FROM employees", 100),
            ("Show employees from IT", "SELECT * FROM employees WHERE department = 'IT'", 20),
            ("Show employees earning more than 50000", "SELECT * FROM employees WHERE salary > 50000", 72),
            ("Show employees with age above 30", "SELECT * FROM employees WHERE age > 30", 76),
            ("Show name and salary of employees", "SELECT name, salary FROM employees", 100),
        ]
        with closing(connect_read_only()) as connection:
            for question, manual_sql, count in cases:
                with self.subTest(question=question):
                    self.app.button(key=f"example_{question}").click().run()
                    self.assertEqual(self.app.text_input(key="question").value, question)
                    self.submit()
                    expected = pd.read_sql_query(manual_sql, connection)
                    assert_frame_equal(self.app.dataframe[0].value, expected)
                    metrics = {metric.label: metric.value for metric in self.app.metric}
                    self.assertEqual(metrics["Returned records"], str(count))
                    self.assertRegex(metrics["Execution time"], r"^\d+\.\d{3} ms$")

    def test_generated_sql_parameters_and_csv_payload(self):
        with patch("streamlit.download_button", wraps=st.download_button) as download:
            self.submit("Show name and salary where salary above 140000")
        self.assertEqual(self.app.code[0].value, "SELECT name, salary FROM employees WHERE salary > ?")
        self.assertIn("Bound parameters: (140000,)", [item.value for item in self.app.text])
        settings = download.call_args.kwargs
        self.assertEqual(settings["mime"], "text/csv")
        self.assertEqual(settings["file_name"], "querybridge_results.csv")
        csv_frame = pd.read_csv(BytesIO(settings["data"]))
        assert_frame_equal(csv_frame, self.app.dataframe[0].value)

    def test_invalid_questions_clear_previous_results(self):
        self.submit("Show employees from IT")
        cases = [
            ("Delete employees", "Unsupported intent"),
            ("Show employees from Atlantis", "Specify one known city or department"),
            ("Show employees from IT and HR", "Only one condition is supported"),
        ]
        for question, message in cases:
            with self.subTest(question=question):
                self.submit(question)
                self.assertIn(message, self.app.error[0].value)
                self.assertFalse(self.app.dataframe)

    def test_empty_results_keep_headers(self):
        self.submit("Show name and salary where salary above 150000")
        self.assertEqual(self.app.info[0].value, "No records matched this question.")
        frame = self.app.dataframe[0].value
        self.assertTrue(frame.empty)
        self.assertEqual(list(frame.columns), ["name", "salary"])

    def test_unavailable_database_displays_error(self):
        with patch("src.database.get_schema", side_effect=sqlite3.OperationalError("unavailable")):
            self.app.run()
        self.assertFalse(self.app.exception)
        self.assertIn("Database unavailable", self.app.error[0].value)
        self.assertFalse(self.app.text_input)
