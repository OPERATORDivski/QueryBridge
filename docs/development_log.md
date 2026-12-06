# Development log

## 2026-12-06 - Environment setup

- Created the database, src, tests, and docs directories, plus the README, dependency list, and Git ignore rules.
- Verified Git 2.56.1.windows.1. The git command was unavailable by name, so Git was run using its full executable path.
- Initialized the local Git repository.
- The py launcher was unavailable. The registry listed Microsoft Store Python 3.12. Its executable returned "Access is denied" in the sandbox. Launching both the app alias and the registered executable outside the sandbox returned "Incorrect function".

- Downloaded and extracted the official Python 3.12.10 NuGet package to local app data. Verified it with python.exe --version and created .venv with python.exe -m venv .venv.
- Ran .venv's python.exe -m pip install -r requirements.txt. Recorded the verified direct dependency versions in requirements.txt.
- Ran .venv's python.exe -m pip check. It reported no broken requirements. An import check confirmed Python 3.12.10, Pandas 3.1.2, NLTK 3.10.4, Streamlit 1.68.0, SQLite 3.49.1, and the standard-library re module.
- Checked Git status and remotes. The virtual environment is ignored, and no remote is configured.

## 2026-12-06 - Phase 2 SQLite database

- Verified and reused the existing Python 3.12.10 virtual environment.
- Implemented `database/create_database.py` and ran it with the virtual
  environment's Python to create `database/company.db`. Seed 42 and a fixed date
  anchor produce reproducible data. Primary-key conflict handling preserves
  existing rows during reruns.
- Added `src/database.py` for read-only connections and schema lookup.
- Ran `python.exe -m unittest discover -s tests -v` with the virtual environment.
  All 8 tests passed. They covered the count, schema and primary key,
  departments, reruns, reproducibility, filtered SELECT queries, data ranges
  and date formats, and write rejection.
- Reran the creation script on `company.db` and verified 100 rows, 100 distinct
  IDs, and 20 rows per department. Observed monthly salaries were INR
  28,000–140,500 and ages were 21–59. SQLite's integrity check returned `ok`.
- Database creation, test execution, and integrity verification completed
  without errors.

## 2026-12-07 - Phase 3 rule-based NLP

- Reused Python 3.12.10 and NLTK 3.10.4 in the existing virtual environment.
  Added `src/nlp_processor.py` with normalization, tokenization, synonym
  mapping, and a rule-based parser for retrieval requests with one optional
  filter. Verified parsing with NLTK's data search path empty.
- During review, expanded the grammar to handle optional articles, questions
  such as “Which employees have a salary greater than 55,000?”, and an age unit
  following an explicit comparison. Added cases for these forms.
- Verified that “Show name and pay for staff where earnings at least INR
  50,000” returned columns `name` and `salary` with the condition
  `salary >= 50000`. Verified that “Show employees with age > 30 and salary >
  50000” raised `ValueError` with “Only one condition is supported.”
- Ran `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
  All 11 tests passed, including 8 database tests and 3 NLP tests covering
  31 accepted questions, 21 expected rejections, and one preprocessing check.
  No assertions failed. Expected rejections included unknown categories,
  missing values or operators, malformed numbers, multiple conditions,
  negation, aggregation, and write requests.

## 2026-12-07 - Phase 4 SQL generation and execution

- Reviewed and reused `process_query()` and `connect_read_only()` with the
  existing Python 3.12.10 environment.
- Added `src/sql_generator.py` to validate structured requests and build
  employee SELECT statements with bound values. Added `src/query_engine.py`
  to execute the generated statements on the read-only connection and return
  SQL, parameters, columns, rows, count, and execution time in milliseconds.
- Ran `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
  All 25 tests passed in 0.086 seconds, including 11 existing tests, 8 SQL
  generator tests, and 6 query engine tests. Six end-to-end questions matched
  manually written SQL for full and projected listings plus salary, age,
  department, and city filters.
- Ran `.\.venv\Scripts\python.exe main.py` with several questions in one session.
  The salary threshold of INR 140,000 returned Aditi Joshi at INR 140,500.
  A threshold above INR 150,000 returned zero rows with the requested headers.
  A deletion request and an employee ID filter produced expected errors.
  The CLI accepted the next question after each error and terminated on `exit`.
- Verified that a missing database produced a clear error without creating a
  file. No unexpected test failures or implementation blockers occurred.
  The engine currently supports one table and one optional condition.

## 2026-12-07 - Natural-language filter regression fix

Reproduced the reported questions with `run_query()` before changing the parser,
then ran the same questions against `company.db` after the fix. Every
“column error” below was `ValueError: Unknown or ambiguous requested columns.`

| Question | Before | After |
| --- | --- | --- |
| Show employees from IT | Column error | 20 rows, department = IT |
| show employees from it | Column error | 20 rows, department = IT |
| Show employees earning more than 50000 | Column error | 72 rows, salary > 50000 |
| Find staff from HR | Column error | 20 rows, department = HR |
| List employees older than 30 | Column error | 76 rows, age > 30 |
| Show employees with age above 30 | 76 rows | 76 rows, age > 30 |
| Show employees from Delhi | Column error | 16 rows, city = Delhi |
| Show name and salary of employees | 100 rows, name and salary | 100 rows, name and salary |
| Show workers with pay above 60000 | 62 rows | 62 rows, salary > 60000 |
| Show all employees | 100 rows | 100 rows |
| Show earning | 100 salary rows | 100 salary rows |
| Show IT | Column error in this checkout, despite the report that it worked | 20 rows, department = IT |

In `process_query()`, the original split recognized only `where`, `with`,
forms of `have` and `are`, and `in`. Synonym mapping already converted
`earning` to `salary`, but without a recognized boundary the entire
request reached `identify_columns()`. That function stripped the leading
`employees` and tried to validate the remaining phrase as column names.
A bare `IT` request also went directly to column validation.

The new boundary rule separates a known table reference such as
`from employees` from a category filter such as `from Delhi`. It also
recognizes a salary comparison or an age phrase such as `older than` or
`younger than` after the employee noun. A standalone known category is
accepted only when it resolves to one column. Condition values still pass
through the existing validation, parameter binding, and read-only execution.

Added 15 accepted and 8 rejected regression inputs in two NLP test methods.
Before the parser fix, these tests exposed 10 unexpected parser errors and
7 mismatches in rejection messages. After the fix, all 27 tests passed with
`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. The end-to-end
recheck also returned `Only one condition is supported.` for “Show employees
from IT and HR” and `Specify one known city or department after 'in' or 'from'.`
for “Show employees from Atlantis.”

The parser still supports one optional filter and a limited set of sentence
patterns. Categories come from the sample data. Unknown or ambiguous
categories, compound conditions, and unsupported retrieval forms are rejected.

## 2026-12-07 - Phase 5 Streamlit application

- Reused Python 3.12.10, Streamlit 1.68.0, and Pandas 3.1.2 in the existing
  virtual environment. Added `app.py`, which reads the schema and live counts
  through the database helpers and submits user questions to `run_query()`.
  The database reported 100 employees across 5 departments.
- Added sidebar examples, a query form, SQL and parameter output, metrics, a
  Pandas results table, and a CSV download. Invalid submissions display the
  parser or execution error and clear previous results.
- Ran `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
  All 33 tests passed in 1.031 seconds, including 27 existing tests and 6
  Streamlit AppTest tests. All five sidebar examples matched hand-written
  SQLite queries, returning 100, 20, 72, 76, and 100 rows in sidebar order.
  AppTest also checked unavailable database handling, unsupported requests,
  empty results, displayed SQL and parameters, and CSV bytes against the
  displayed dataframe. The CSV check inspected the payload passed to the
  download widget.
- Started `.\.venv\Scripts\python.exe -m streamlit run app.py` with headless
  loopback options. The app root and health endpoint both returned HTTP 200,
  and the health endpoint returned `ok`. Stopped the verification server.
- AppTest emitted Streamlit's expected bare-mode `missing ScriptRunContext`
  warning from the main test thread. The interface tests had no exceptions
  or failures. The UI uses the existing one-table, one-condition parser,
  SQL allowlists, parameter binding, and read-only connection.

## 2026-12-07 - Phase 6 research evaluation

- Wrote 60 questions in six categories with expected behavior, canonical SQL,
  parameters, and independent SQLite reference statements. Ran
  `.\.venv\Scripts\python.exe -m evaluation.run_evaluation --check-questions`
  before evaluation and verified no normalized prompt matched an existing test
  string. Retained the complete question set and all failures.
- Ran `.\.venv\Scripts\python.exe -m evaluation.run_evaluation`. SQL generation
  and execution accuracy were both 38/50 (76.0%). Rejection accuracy was 10/10
  (100.0%). Mean SQLite execution and fetch time was 0.102521 ms across 38
  completed queries. Twelve intended retrievals were rejected by the parser.
- Added the per-question CSV, two Matplotlib PNG graphs, and an evaluation
  report. The report cites the existing Phase 4.1 reproductions for historical
  before-and-after evidence. The NLP engine and query execution code were
  left intact during the benchmark.
- The sandbox blocked the Matplotlib download, then could not read the package
  installed in the temporary target. Installed and rendered outside the
  sandbox with scoped escalations. Matplotlib 3.11.2 generated both graphs
  from the saved CSV without modifying application dependencies.
- Ran `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
  All 33 existing tests passed in 1.046 seconds.

## 2026-12-07 - Online Retail import

- Imported all 541,909 rows from the supplied UCI workbook with openpyxl 3.1.5.
  Verified the original missing-value, duplicate, country, negative-quantity,
  and price counts in SQLite. Added country, quantity, and unit-price indexes.
- Added a read-only retail preview that binds filter values and limits results
  in SQLite before building the dataframe. The employee parser and evaluation
  were left intact.
- The first retail AppTest run selected the wrong widget by position. Assigned
  the country selector a stable key and reran the suite. All 36 tests passed.
- Verified the 76.64 MiB database in a local Git archive and launched Streamlit
  from the extracted deployment files. HTTP checks passed, and AppTest
  displayed 100 rows without the workbook. The retail update was not published.
  [Retail import notes](retail_import.md)

## 2026-12-07 - Retail natural-language queries and evaluation

- Connected Online Retail to the rule-based NLP, allowlisted SQL generator,
  and shared read-only query engine. Streamlit selects the retail database
  explicitly and keeps manual filters available. The retail SQL binds values
  and caps the result at 100 rows in import order.
- Evaluated a fixed set of 25 intended retrievals and 5 expected rejections
  against independent SQLite references. SQL generation and execution each
  matched 20/25 (80.0%), rejection matched 5/5 (100.0%), and mean SQLite
  execution and fetch time was 4.602200 ms over 20 completed queries. Retained
  all five failed phrases in the retail report and CSV. Matplotlib 3.11.2
  rendered both graphs.
- Ran all 38 automated tests successfully and replayed the 60 employee
  benchmark cases in memory. Every archived employee outcome and non-timing
  field matched, with the original evaluation files preserved.
  [Retail evaluation report](../evaluation/retail/evaluation_report.md)
- The first release staging attempt hit a Windows ACL inherited from a private
  staging directory. Restored the generated file's inherited directory
  permissions and verified its SHA-256 did not change. The importer now stages
  a sibling file before replacement so future imports inherit the target
  directory permissions.

## 2026-12-07 - Streamlit retail execution regression

- The reported hosted TypeError was at the call passing `dataset="retail"`.
  The current checkout's imported engine accepted that keyword, and local
  AppTest did not reproduce the crash with the current import. A regression
  test reproduced an unexpected-keyword TypeError with the historical
  employee-only signature. Hosted logs were unavailable, so the exact
  exception message and loaded module version were not independently verified.
- Routed the retail form through `run_retail_query()`, which uses the shared
  read-only executor and binds filter values. Kept the general query entry
  point available for both datasets. Added support for a standalone country
  filter such as “Show from Germany” in retail mode.
- The actual form returned 100 rows for each of the three country requests
  and the negative-quantity SKU and price request. The regression test
  matched every returned row against reference SQL. “Delete all transactions”
  showed a friendly rejection and cleared the result. All 39 tests passed.
  An in-memory replay matched every saved non-timing outcome across 60
  employee and 30 retail cases.
