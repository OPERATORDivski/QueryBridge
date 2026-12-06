"""Verify retail preprocessing and the shipped bounded preview."""

import unittest
from contextlib import closing
from datetime import datetime
from pathlib import Path

from streamlit.testing.v1 import AppTest

from database.import_retail import convert_row
from src.database import connect_read_only
from src.query_engine import run_query
from src.retail import RETAIL_PATH, get_retail_countries, preview_retail


class RetailTests(unittest.TestCase):
    def test_row_conversion_keeps_negative_quantity_text_codes_and_nulls(self):
        row = ("C123456", "12345A", None, -2, datetime(2011, 1, 2, 10, 30), 0, None, "France")
        self.assertEqual(
            convert_row(row),
            ("C123456", "12345A", None, -2, "2011-01-02T10:30:00", 0, None, "France"),
        )

    def test_preview_matches_sql_and_is_capped(self):
        columns, rows = preview_retail("France", 2, 10)
        with closing(connect_read_only(RETAIL_PATH)) as connection:
            reference = connection.execute("""
                SELECT * FROM retail_transactions
                WHERE country = 'France' AND quantity >= 2 AND unit_price <= 10
                ORDER BY rowid LIMIT 100
            """)
            self.assertEqual(rows, reference.fetchall())
            self.assertEqual(columns, [column[0] for column in reference.description])
        self.assertEqual(len(rows), 100)
        self.assertEqual(len(preview_retail()[1]), 100)
        self.assertEqual(len(get_retail_countries()), 38)

    def test_streamlit_retail_dataset_displays_only_a_preview(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_path)).run()
        app.sidebar.selectbox[0].set_value("Online Retail").run()
        app.radio[0].set_value("Manual filters").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.dataframe[0].value), 100)
        app.selectbox(key="retail_country").set_value("France").run()
        self.assertFalse(app.exception)
        self.assertEqual(set(app.dataframe[0].value["country"]), {"France"})
        self.assertEqual(len(app.dataframe[0].value), 100)

    def test_retail_nlp_filters_and_projects_columns(self):
        result = run_query("List stock code and sales price where invoice is 536365", dataset="retail")
        self.assertEqual(result["parameters"], ("536365", 100))
        self.assertEqual(result["columns"], ["stock_code", "unit_price"])
        self.assertEqual(result["record_count"], 7)

    def test_retail_nlp_alphanumeric_cloud_ui_and_write_rejection(self):
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_path)).run()
        app.sidebar.selectbox[0].set_value("Online Retail").run()
        app.text_input(key="retail_question").set_value("List SKU where SKU is 85123a")
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(set(app.dataframe[0].value["stock_code"]), {"85123A"})
        self.assertEqual(len(app.dataframe[0].value), 100)
        app.text_input(key="retail_question").set_value("Delete orders")
        app.button[0].click().run()
        self.assertIn("Unsupported intent", app.error[0].value)
        self.assertFalse(app.dataframe)
