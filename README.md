# QueryBridge

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://querybridge-toquupx42djbxxser2nf52.streamlit.app/)

QueryBridge is an MCA AI/ML minor project on natural-language-to-SQL query generation. The minor project covers approximately 30% of the planned system. The planned approach uses rule-based NLP with NLTK and regular expressions, SQLite for storage, Pandas for tabular data, and Streamlit for the interface.

## Live Demo

Open [QueryBridge on Streamlit Community Cloud](https://querybridge-toquupx42djbxxser2nf52.streamlit.app/) directly in your browser. You can ask questions about the sample employee database without installing Python or any project dependencies.

## Environment setup

Run these PowerShell commands from the project root with a working Python 3.12 installation. If the Python launcher is unavailable, use the full path to a working Python 3.12 executable in the first command.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import sqlite3, re, pandas, nltk, streamlit; print(pandas.__version__, nltk.__version__, streamlit.__version__)"
```

## Project structure

- `database/` holds the SQLite database and its creation script.
- `src/` holds the database helpers, NLP parser, SQL generator, and query engine.
- `tests/` holds the database, NLP, SQL generator, and query engine tests.
- `docs/` holds the development log.

## Phase 2 database

`database/company.db` contains 100 fictional employees, with 20 each in IT, HR,
Finance, Sales, and Marketing. The `employees` table stores the integer primary
key `employee_id`, text fields `name`, `department`, `city`, and `joining_date`,
and integer fields `salary` and `age`. Salaries are monthly INR amounts within
25,000–150,000, ages are within 21–60, and joining dates use `YYYY-MM-DD`.

From the project root, use the existing virtual environment to create the database
or run the tests.

```powershell
.\.venv\Scripts\python.exe database\create_database.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

`create_database()` creates the table and inserts sample rows in a transaction.
The generator uses seed 42 and stable employee IDs. Reruns skip IDs already
present, preserving existing rows. The database path is relative to the script.

`src.database.connect_read_only()` opens the existing database in SQLite's
read-only mode. Callers close the connection when finished.
`src.database.get_schema()` opens and closes its own connection and returns a
dictionary mapping each table name to its ordered list of `(column_name, type)`
pairs. Both helpers default to the project database. Tests use temporary
databases so they can exercise creation and reruns independently.

## Phase 3 rule-based NLP

`src.nlp_processor.process_query(question)` normalizes capitalization and
whitespace, tokenizes with NLTK's `RegexpTokenizer`, removes sentence-ending
punctuation, and maps synonyms and comparison phrases to canonical names and
operators. The tokenizer needs no corpus downloads. Comparison words and
operators, signs, decimal points, and thousands separators survive tokenization.

For example, “Show name and pay for staff where earnings at least INR 50,000”
returns this Python dictionary.

```python
{
    "intent": "retrieve",
    "table": "employees",
    "requested_columns": ["name", "salary"],
    "condition_column": "salary",
    "operator": ">=",
    "value": 50000,
}
```

Use retrieval phrases such as “show,” “list,” or “which,” followed by the
employee table or a list of columns. A full employee listing uses
`requested_columns: ['*']`. Without a filter, the three condition fields
are `None`. Salary and age filters accept whole numbers and require a
comparison, with equality implied by phrases such as “45 years old.”
Department and city filters accept equality with categories from the sample
database, such as “List staff in HR” or “Show employees where city is Pune.”

The parser supports one optional filter. Unsupported or ambiguous input
raises `ValueError` with a reason. Examples include requests with multiple
conditions, missing numeric comparisons, unknown categories, negation,
aggregation, sorting, or writes. The output describes the retrieval request
for the SQL generator.

Run both test suites from the project root.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The Phase 3 run passed all 11 tests, including 8 database tests and 3 NLP tests.
The NLP tests checked 31 accepted questions, 21 expected rejections, and
preservation of meaningful tokens during preprocessing.

## Phase 4 SQL generation and execution

Run the CLI from the project root using the existing virtual environment.

```powershell
.\.venv\Scripts\python.exe main.py
```

Enter a question about employees and type `exit` to quit. The CLI displays
the generated SQL, bound parameters, column headers, rows, count, and elapsed
time. It prints an error for unsupported input and prompts for another question.

- `src.sql_generator.generate_sql(request)` checks the parsed dictionary
  against explicit allowlists for the employees table, retrieval intent,
  projection and filter columns, and comparison operators. It returns an SQL
  string and a parameter tuple. Each condition value is bound to a `?`
  placeholder.
- `src.query_engine.run_query(question)` uses the NLP parser and the existing
  read-only SQLite connection. It returns `sql`, `parameters`, `columns`,
  `rows`, `record_count`, and `execution_time_ms`. Timing covers SQLite
  execution and fetching the results. Invalid questions raise `ValueError`,
  and database failures raise `QueryExecutionError`.

For example, “Show name and pay for staff where earnings at least INR 140,000”
produced `SELECT name, salary FROM employees WHERE salary >= ?` with parameters
`(140000,)`. The sample database returned one row, Aditi Joshi with a monthly
salary of INR 140,500. “Show name and salary where salary above 150000” returned
zero rows and retained the `name` and `salary` headers.

Queries support the employees table and one optional condition. Salary and age
support integer comparisons. Department and city support equality.
Employee ID, name, and joining date can be selected. Filtering by those columns,
sorting, joins, aggregation, and write operations are outside the current grammar.
Row ordering is unspecified.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

All 25 tests passed in the Phase 4 run. Six end-to-end questions matched
independently written SQL. Other checks covered invalid inputs, rejected SQL
syntax, literal parameter binding, empty results, and a missing database.

## Phase 5 Streamlit application

Run from the project root with the existing virtual environment.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the local URL printed by Streamlit, usually `http://localhost:8501`.
The page shows the read-only database status and live employee and department
counts. Enter a question or click an example in the sidebar to fill the question
field, then select **Generate SQL and Execute**. The page displays the
parameterized SQL, bound parameters, execution time, record count, and a Pandas
table. **Download results as CSV** exports the displayed rows and headers.

The sidebar lists the schema and supported operations. Queries cover the
employees table with one optional salary, age, department, or city filter.
Joins, sorting, aggregation, write operations, and multiple filters are
outside the current grammar.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The Phase 5 run passed all 33 tests, including 6 Streamlit AppTest tests.
All five sidebar examples matched manually written SQL. The tests also
checked unsupported questions, empty results, database status, and the CSV
payload. A local server smoke test returned HTTP 200 for the app and health
endpoint.

## Phase 6 research evaluation

The fixed [benchmark](evaluation/questions.csv) contains 60 questions across six
categories, with expected behavior, canonical SQL and parameters, and
hand-written SQLite references. The [results](evaluation/results.csv) retain
all 60 outcomes. The [evaluation report](evaluation/evaluation_report.md)
describes the scoring rules, failure cases, graphs, and Phase 4.1 evidence.

The current system matched the expected SQL and reference results for 38 of
50 retrieval questions (76.0%). It correctly rejected all 10 unsupported or
ambiguous questions. Mean SQLite execution and fetch time was 0.102521 ms
across 38 completed queries. All 33 existing tests passed.

Run the evaluation from the project root. This rewrites the results CSV with
fresh timing measurements. The report includes the optional Matplotlib setup
and plot reproduction command.

```powershell
.\.venv\Scripts\python.exe -m evaluation.run_evaluation
```

## Online Retail preview

Choose **Online Retail** in the Streamlit sidebar and enter a natural-language
question such as “Show orders from France” or “List SKU and price where
quantity is below 0.” An optional manual filter view is also available. The
retail NLP mode supports column selection, one country or identifier equality
filter, or one quantity or unit-price comparison. SQLite returns at most 100
rows in import order.

The [retail benchmark](evaluation/retail/evaluation_report.md) measured 80.0%
SQL generation accuracy, 80.0% execution accuracy, 100.0% rejection accuracy,
and 4.602200 ms mean SQLite execution and fetch time across 20 completed queries.
The employee benchmark is separate. See the [retail import notes](docs/retail_import.md)
for attribution, preprocessing, and deployment requirements.
