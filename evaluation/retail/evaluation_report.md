# QueryBridge Online Retail evaluation

- **Run date** 7 December 2026
- **Dataset** 541,909 imported UCI Online Retail transaction lines
- **Scope** Read-only, deterministic previews of up to 100 matching rows

## Method

[questions.csv](questions.csv) fixed the expected behavior, canonical parameterized
SQL, parameters and independently written reference SQL before execution. It
contains 25 valid retrieval intents across five categories and five requests
expected to be rejected. The pre-run SHA-256 was
`5d76b6dd3a891eea1ba8b1f85e1f86900350d45f3611541d19815ba361f39cf7`.

The benchmark called the parser and SQL generator to score the parameterized
statement and bound values, then executed each question through the existing query
engine with the retail dataset selected. The references use literal values and
generally reverse comparison operands. They run in a separate read-only connection
and apply the same fixed `ORDER BY rowid LIMIT 100` preview policy. Result scoring
requires the same column order, row count, and rows in sequence, including
duplicates and NULLs. Expected retrievals that were rejected count as failures
for both SQL generation and execution. Correct rejection requires a parser or
validation error and no generated SQL.

## Actual results

| Metric | Result |
| --- | ---: |
| SQL generation accuracy | 20/25 (80.0%) |
| Execution accuracy | 20/25 (80.0%) |
| Rejection accuracy | 5/5 (100.0%) |
| Mean SQLite execution and fetch time | 4.602200 ms over 20 completed queries |

| Category | SQL matches | Result matches | Correct rejections | Mean SQLite time |
| --- | ---: | ---: | ---: | ---: |
| Basic retrieval | 4/5 | 4/5 | | 0.229 ms |
| Column selection | 4/5 | 4/5 | | 0.158 ms |
| Categorical filters | 5/5 | 5/5 | | 4.022 ms |
| Numerical filters | 4/5 | 4/5 | | 11.285 ms |
| Synonyms and variation | 3/5 | 3/5 | | 8.415 ms |
| Unsupported or destructive | | | 5/5 | |

All 20 completed queries matched the independent SQLite results, including a
correctly empty result. There were no SQLite execution errors. The recorded
time measures the engine's execution and fetch only. It excludes NLP, country
lookup during parsing, connection setup, dataframe creation, and network time.
This is one local run on one database. Timing varies with query selectivity,
SQLite's query plan, and cache state.

![Retail evaluation accuracy](accuracy.png)

![Mean retail SQLite execution time by category](execution_time.png)

## Failed valid cases

| ID | Question | Recorded outcome |
| --- | --- | --- |
| 05 | Could you list the transactions? | Unsupported intent. The opening is outside the shared retrieval grammar. |
| 10 | Show invoice numbers and transaction dates | Unknown or ambiguous requested retail columns. These plural phrases are outside the retail alias list. |
| 16 | Retrieve transactions where units sold are below 0 | Specify a comparison operator for quantity. The parser recognizes `below` directly or after `is`, and this case uses `are`. |
| 22 | Which orders are from the United Kingdom? | Unknown or ambiguous requested retail columns. The extra `are` remains in the projection. |
| 23 | Show item description and unit price where invoice id equals 536366 | Expected one alphanumeric identifier for invoice_no. This grammar recognizes `equal to` and `=`. |

All five failures stopped before SQL generation. The five expected rejections
covered three write or destructive requests, a compound condition, and aggregation.
The complete [results CSV](results.csv) retains every case and actual diagnostic.

## Reproduction and limitations

```powershell
.\.venv\Scripts\python.exe -m evaluation.run_retail_evaluation --check-questions
.\.venv\Scripts\python.exe -m evaluation.run_retail_evaluation
.\.venv\Scripts\python.exe -m evaluation.run_retail_evaluation --plots-only
```

The plot command needs Matplotlib, installed separately from the application.
The archived plots were rendered with Matplotlib 3.11.2. Rerunning the
evaluation replaces its retail CSV with fresh timings. The employee benchmark
remains in its original files. An in-memory verification reproduced all 60
employee cases' saved non-timing results after the integration.

The retail grammar supports one condition, all or selected columns, equality
on known country labels and alphanumeric invoice, stock, or customer
identifiers, integer quantity comparisons, and decimal unit-price comparisons.
Date and description are projection fields. Free-form phrasing, punctuation
in identifiers, missing-value filters, aggregation, joins, user-specified
sorting, compound filters, and writes are outside scope. This benchmark is a
small project-authored sample and does not estimate general language coverage.
