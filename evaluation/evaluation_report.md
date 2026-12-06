# QueryBridge Phase 6 evaluation

- **Date** 7 December 2026
- **System** Existing QueryBridge rule-based parser and read-only SQLite query engine
- **Data** 100 fictional employees in five departments

## Method

The benchmark used 60 newly written questions, ten in each of six categories.
The first five categories contain 50 questions with a definite meaning that can
be expressed using the project's SQL scope. These include natural paraphrases
whose wording may fall outside the parser's grammar. The sixth category
contains ten questions expected to be rejected.

[questions.csv](questions.csv) records the expected behavior, canonical
parameterized SQL, bound parameters, and independently written reference SQL.
These expectations were fixed before running the questions. The runner checked
for duplication against string literals in the automated tests after normalizing
capitalization, whitespace, and terminal punctuation. The pre-run SHA-256 of
the question file was
`290c654ec8c2e27873aef65b9a10a0c8da9603b15c16e67451868811b3d13515`.

The evaluator ran every question through the existing query engine using Python
3.12.10. It also called the existing parser and generator separately so SQL
generation could be scored even if database execution failed. It ran the
hand-written reference SQL through a separate read-only SQLite connection.
Reference conditions use literal values and generally reverse the operand
order from the canonical parameterized statement.

- **SQL generation accuracy** counts exact matches on the predeclared SQL string
  and typed parameter values, divided by the 50 expected retrievals. This
  measures the generator's canonical output format.
- **Execution accuracy** compares returned column names in order, record count,
  and row contents, including duplicate multiplicity. Row order is ignored
  because these queries do not specify sorting. The denominator is all 50
  expected retrievals, including those rejected before SQL was generated.
- **Rejection accuracy** counts questions with an expected rejection that
  produced no SQL and raised `ValueError`, divided by 10. Specific error wording
  was recorded and did not determine the score.
- **Average execution time** is the arithmetic mean of the engine's SQLite
  execution-and-fetch time for completed queries. The engine starts its timer
  after opening the connection. Parser, generator, and UI time are excluded.

## Measured results

| Metric | Result |
| --- | ---: |
| SQL generation accuracy | 38/50 (76.0%) |
| Execution accuracy | 38/50 (76.0%) |
| Rejection accuracy | 10/10 (100.0%) |
| Mean SQLite execution and fetch time | 0.102521 ms (38 queries) |

| Category | Correct SQL | Correct result | Correct rejection | Mean SQLite time |
| --- | ---: | ---: | ---: | ---: |
| Basic retrieval | 8/10 | 8/10 | | 0.164 ms |
| Specific column selection | 7/10 | 7/10 | | 0.109 ms |
| Numerical conditions | 8/10 | 8/10 | | 0.069 ms |
| Categorical conditions | 8/10 | 8/10 | | 0.079 ms |
| Synonyms and sentence variations | 7/10 | 7/10 | | 0.091 ms |
| Unsupported and ambiguous requests | | | 10/10 | |

Each completed query matched its SQL expectation and reference result, including
two queries whose correct result contained zero rows. All 12 incorrect retrieval
cases stopped before SQL generation. SQLite reported no execution errors.
The total of 22 rejections includes those 12 false rejections and 10 correct
rejections. [results.csv](results.csv) contains all 60 outcomes.

![SQL generation, execution, and rejection accuracy](accuracy.png)

![Mean SQLite execution and fetch time by category](execution_time.png)

## Failed retrieval cases

| ID | Question | Observed diagnostic |
| --- | --- | --- |
| 09 | What are all the employee records? | Unknown or ambiguous requested columns. |
| 10 | Could you list the staff? | Unsupported intent. |
| 12 | Retrieve the age of every employee | Unknown or ambiguous requested columns. |
| 17 | What are the joining dates of employees? | Unknown or ambiguous requested columns. |
| 18 | Show names and employee IDs of workers | Unknown or ambiguous requested columns. |
| 29 | Find staff making over INR 90,000 | Unknown or ambiguous requested columns. |
| 30 | Show employees aged 28 or younger | Only one condition is supported. |
| 39 | List Pune-based employees | Unknown or ambiguous requested columns. |
| 40 | Show staff belonging to the IT department | Unknown or ambiguous requested columns. |
| 44 | Which workers have an income of at least INR 72,000? | Specify a comparison operator for salary. |
| 48 | What do employees in HR earn? | Unsupported intent. |
| 49 | Show staff with pay no higher than 45500 | Specify a comparison operator for salary. |

The errors show gaps in retrieval openings, plural column labels, clause
boundaries, and comparison phrasing. In case 30, the parser treats the word
“or” as a signal for multiple conditions even though “28 or younger”
expresses a single inclusive age comparison. The CSV retains the full error
messages. The NLP engine was kept fixed during the evaluation.

## Phase 4 parsing problem and Phase 4.1 fix

The [development log](../docs/development_log.md#2026-12-07---natural-language-filter-regression-fix)
records the earlier end-to-end reproduction. After synonym mapping, the Phase 4
parser split only on a fixed set of connectors. It passed phrases such as
“from IT” and “earning more than 50000” to requested-column validation,
which rejected the request before SQL generation. Phase 4.1 added boundaries
for category and comparison suffixes while preserving table references such as
“from employees.” The fix also accepted standalone categories that resolve to
one column.

| Historical question | Before Phase 4.1 | After Phase 4.1 |
| --- | --- | --- |
| Show employees from IT | Unknown or ambiguous requested columns. | 20 rows |
| show employees from it | Unknown or ambiguous requested columns. | 20 rows |
| Show employees earning more than 50000 | Unknown or ambiguous requested columns. | 72 rows |
| Show IT | Same error in the reproduced checkout | 20 rows |
| Show all employees | 100 rows | 100 rows |
| Show earning | 100 salary rows | 100 salary rows |

These results come from the recorded Phase 4.1 verification. The Phase 6
question set was run only against the current implementation, so it provides
no 60-question pre-fix baseline.

## Limitations and reproduction

The questions were authored for this project and have ten examples per category.
They sample the grammar and its neighboring phrasing. They cannot establish
accuracy for arbitrary users, unseen databases, or other domains. Rejection
accuracy here covers ten chosen unsupported or ambiguous requests. Timing comes
from a single local pass on a 100-row database and can vary with cache state
and system load.

From the project root, run the benchmark and existing tests with:

```powershell
.\.venv\Scripts\python.exe -m evaluation.run_evaluation --check-questions
.\.venv\Scripts\python.exe -m evaluation.run_evaluation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

All 33 existing automated tests passed in 1.046 seconds. For plots, the run used
Matplotlib 3.11.2 in a temporary package directory so application dependencies
were left intact. Run the following in a fresh PowerShell session to regenerate
only the plots from the recorded CSV. Regenerating the CSV itself measures new
execution times.

```powershell
$phase6PlotPath = Join-Path $env:TEMP 'querybridge-phase6-matplotlib'
.\.venv\Scripts\python.exe -m pip install --target $phase6PlotPath matplotlib==3.11.2
$env:PYTHONPATH = $phase6PlotPath
.\.venv\Scripts\python.exe -m evaluation.run_evaluation --plots-only
```
