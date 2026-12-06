"""Exercise supported requests and expected parser rejections."""

import unittest

from src.nlp_processor import (
    map_synonyms,
    normalize_text,
    process_query,
    remove_punctuation,
    tokenize,
)


class NLPProcessorTests(unittest.TestCase):
    def test_preprocessing_keeps_meaningful_tokens(self):
        text = normalize_text("  STAFF   PAY  >= 50,000.50, NOT less than 30,000? ")
        tokens = map_synonyms(remove_punctuation(tokenize(text)))
        self.assertEqual(tokens, [
            "employees", "salary", ">=", "50,000.50", ",",
            "not", "less", "than", "30,000",
        ])

    def test_retrieval_requests(self):
        cases = [
            ("SHOW ALL EMPLOYEES!", ["*"], None, None, None),
            ("List staff.", ["*"], None, None, None),
            ("Display workers", ["*"], None, None, None),
            ("Get employee", ["*"], None, None, None),
            ("Show employee ID, name, and location", ["employee_id", "name", "city"], None, None, None),
            ("List employee names", ["name"], None, None, None),
            ("What are the names?", ["name"], None, None, None),
            ("Show salary and joining date of staff", ["salary", "joining_date"], None, None, None),
            ("Show employees where salary greater than 50,000", ["*"], "salary", ">", 50_000),
            ("Show staff with earnings more than INR 65,000", ["*"], "salary", ">", 65_000),
            ("Find workers with pay above \u20b970,000", ["*"], "salary", ">", 70_000),
            ("List employees where income is less than 80000", ["*"], "salary", "<", 80_000),
            ("Show employees with earning below 60000", ["*"], "salary", "<", 60_000),
            ("Display staff where pay at least 75,000", ["*"], "salary", ">=", 75_000),
            ("Which employees have a salary greater than 55,000?", ["*"], "salary", ">", 55_000),
            ("List names of staff where salary<=90000", ["name"], "salary", "<=", 90_000),
            ("Show workers where age under 30", ["*"], "age", "<", 30),
            ("Show staff with age exactly 35", ["*"], "age", "=", 35),
            ("List employees where age equal to 40", ["*"], "age", "=", 40),
            ("Which employees are above 30 years old?", ["*"], "age", ">", 30),
            ("Which workers are 45 years old?", ["*"], "age", "=", 45),
            ("Show employees where age at most 60", ["*"], "age", "<=", 60),
            ("Show workers with years old at least 25", ["*"], "age", ">=", 25),
            ("Show employees where age is at least 25 years old", ["*"], "age", ">=", 25),
            ("List workers in HR", ["*"], "department", "=", "HR"),
            ("Show employee names where division is finance", ["name"], "department", "=", "Finance"),
            ("Show staff with department equal to iT", ["*"], "department", "=", "IT"),
            ("List employees in department Sales", ["*"], "department", "=", "Sales"),
            ("Show staff in Bengaluru", ["*"], "city", "=", "Bengaluru"),
            ("Show name and salary for workers where LOCATION = mUmbAi", ["name", "salary"], "city", "=", "Mumbai"),
            ("Display workers where city exactly Pune", ["*"], "city", "=", "Pune"),
        ]
        for question, columns, column, operator, value in cases:
            with self.subTest(question=question):
                self.assertEqual(process_query(question), {
                    "intent": "retrieve",
                    "table": "employees",
                    "requested_columns": columns,
                    "condition_column": column,
                    "operator": operator,
                    "value": value,
                })

    def test_unsupported_and_ambiguous_requests(self):
        cases = [
            ("", "non-empty"),
            ("Delete employees in IT", "Unsupported intent"),
            ("How many employees are in Mumbai?", "Unsupported intent"),
            ("Show average salary of employees", "ambiguous requested columns"),
            ("Show employees ordered by salary", "ambiguous requested columns"),
            ("Show employees and projects", "ambiguous requested columns"),
            ("Show employees with age between 20 and 40", "Only one condition"),
            ("Show employees where age > 30 and salary > 50000", "Only one condition"),
            ("List staff in IT or Sales", "Only one condition"),
            ("Show workers not in IT", "Negation"),
            ("Show employees where department != HR", "Negation"),
            ("Show employees where salary 50,000", "comparison operator"),
            ("Show employees where salary greater than", "whole number"),
            ("Show employees where salary > 50,00", "whole number"),
            ("Show employees where salary > 50,000.50", "whole number"),
            ("List employees where city > Pune", "Only equality"),
            ("Show staff with division Engineering", "known department"),
            ("Show employees in Atlantis", "known city or department"),
            ("Show workers where name exactly Kavya", "Filters are supported"),
            ("Show employees with above 50000", "condition with a column"),
            ("Show employees in", "ambiguous requested columns"),
        ]
        for question, message in cases:
            with self.subTest(question=question):
                with self.assertRaisesRegex(ValueError, message):
                    process_query(question)

    def test_natural_filter_and_projection_variations(self):
        cases = [
            ("Show employees from IT", ["*"], "department", "=", "IT"),
            ("show employees from it", ["*"], "department", "=", "IT"),
            ("Show employees earning more than 50000", ["*"], "salary", ">", 50_000),
            ("Find staff from HR", ["*"], "department", "=", "HR"),
            ("List employees older than 30", ["*"], "age", ">", 30),
            ("Show employees with age above 30", ["*"], "age", ">", 30),
            ("Show employees from Delhi", ["*"], "city", "=", "Delhi"),
            ("Show name and salary of employees", ["name", "salary"], None, None, None),
            ("Show workers with pay above 60000", ["*"], "salary", ">", 60_000),
            ("Show IT", ["*"], "department", "=", "IT"),
            ("Show earning", ["salary"], None, None, None),
            ("Show name and salary from workers", ["name", "salary"], None, None, None),
            ("Show names from employees from Delhi", ["name"], "city", "=", "Delhi"),
            ("List names of staff earning at least INR 65,000", ["name"], "salary", ">=", 65_000),
            ("Find workers who are younger than 35 years old", ["*"], "age", "<", 35),
        ]
        for question, columns, column, operator, value in cases:
            with self.subTest(question=question):
                self.assertEqual(process_query(question), {
                    "intent": "retrieve",
                    "table": "employees",
                    "requested_columns": columns,
                    "condition_column": column,
                    "operator": operator,
                    "value": value,
                })

    def test_new_filter_forms_preserve_rejections(self):
        cases = [
            ("Show employees from IT and HR", "Only one condition"),
            ("Show employees earning more than 50000 and older than 30", "Only one condition"),
            ("Show employees older than 30 with pay above 60000", "Only one condition"),
            ("Show employees from Atlantis", "known city or department"),
            ("Show employees from Delhi from IT", "Only one condition"),
            ("Show employees earning 50000", "ambiguous requested columns"),
            ("Show employees older than", "whole number"),
            ("Show employees from IT; SELECT 1", "known city or department"),
        ]
        for question, message in cases:
            with self.subTest(question=question):
                with self.assertRaisesRegex(ValueError, message):
                    process_query(question)
