"""Evaluate the fixed question set with SQLite references, then plot the results."""

import argparse
import ast
import csv
import hashlib
import json
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import mean

from src.database import connect_read_only
from src.query_engine import QueryExecutionError, build_query, run_query


DIRECTORY = Path(__file__).resolve().parent
QUESTIONS = DIRECTORY / "questions.csv"
RESULTS = DIRECTORY / "results.csv"


def normalize(text):
    """Ignore casing, terminal sentence punctuation, and spacing for overlap checks."""
    return " ".join(text.strip().rstrip(".?!").casefold().split())


def load_questions():
    with QUESTIONS.open(encoding="utf-8", newline="") as source:
        cases = list(csv.DictReader(source))
    frequencies = Counter(case["category"] for case in cases)
    prompts = {normalize(case["question"]) for case in cases}
    existing_literals = {
        normalize(node.value)
        for path in (DIRECTORY.parent / "tests").glob("test_*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    if len(cases) != 60 or len(prompts) != 60 or sorted(frequencies.values()) != [10] * 6:
        raise ValueError("Expected ten distinct prompts per evaluation category.")
    if overlap := prompts & existing_literals:
        raise ValueError(f"Prompts already in automated tests: {sorted(overlap)}")
    return cases


def evaluate_case(case, reference_connection, *, build=build_query, execute=run_query, ordered=False):
    expects_rows = case["expected_behavior"] == "execute"
    expected_columns = []
    expected_rows = []
    if expects_rows:
        cursor = reference_connection.execute(case["reference_sql"])
        expected_columns = [column[0] for column in cursor.description]
        expected_rows = cursor.fetchall()

    # Score SQL generation independently of whether SQLite execution succeeds.
    sql, parameters = "", ()
    try:
        sql, parameters = build(case["question"])
    except ValueError:
        pass  # The engine call below records the actual rejection message.

    result, error, outcome = {}, "", "executed"
    try:
        result = execute(case["question"])
    except ValueError as exception:
        outcome, error = "rejected", str(exception)
    except QueryExecutionError as exception:
        outcome, error = "execution_error", str(exception)

    sql_match = sql == case["expected_sql"] and list(parameters) == json.loads(
        case["expected_parameters"]
    )
    execution_match = (
        outcome == "executed"
        and result["columns"] == expected_columns
        and result["record_count"] == len(expected_rows)
        and (result["rows"] == expected_rows if ordered else Counter(result["rows"]) == Counter(expected_rows))
    )
    return {
        **case,
        "actual_behavior": outcome,
        "generated_sql": result.get("sql", sql),
        "bound_parameters": json.dumps(result.get("parameters", parameters)) if sql else "",
        "expected_row_count": len(expected_rows) if expects_rows else "",
        "actual_row_count": result.get("record_count", ""),
        "execution_time_ms": result.get("execution_time_ms", ""),
        "sql_match": sql_match if expects_rows else "",
        "execution_match": execution_match if expects_rows else "",
        "rejection_match": not sql and outcome == "rejected" if not expects_rows else "",
        "error": error,
    }


def print_summary(results):
    for name in ("sql_match", "execution_match", "rejection_match"):
        scored = [row[name] for row in results if row[name] != ""]
        print(f"{name}: {sum(scored)}/{len(scored)} ({100 * mean(scored):.1f}%)")

    groups = {}
    for category in dict.fromkeys(row["category"] for row in results):
        group = [row for row in results if row["category"] == category]
        samples = [row["execution_time_ms"] for row in group if row["execution_time_ms"] != ""]
        if samples:
            groups[category] = (len(samples), mean(samples))
        print(category, Counter(row["actual_behavior"] for row in group), groups.get(category))
    all_times = [row["execution_time_ms"] for row in results if row["execution_time_ms"] != ""]
    if all_times:
        print(f"Average engine execution time: {mean(all_times):.6f} ms (n={len(all_times)})")
    for row in results:
        if False in (row["sql_match"], row["execution_match"], row["rejection_match"]):
            print(f'{row["id"]} | {row["question"]} | {row["error"] or row["actual_behavior"]}')
    return groups


def plot_results(results, timings, directory=DIRECTORY, title="QueryBridge evaluation"):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    labels = ("SQL generation", "Execution", "Rejection")
    fields = ("sql_match", "execution_match", "rejection_match")
    scores = [[row[field] for row in results if row[field] != ""] for field in fields]
    figure, axis = plt.subplots(figsize=(7, 3.5), layout="constrained")
    bars = axis.bar(labels, [100 * mean(score) for score in scores], color="#26657c")
    axis.bar_label(bars, [f"{sum(score)}/{len(score)}" for score in scores], padding=3)
    axis.set(ylim=(0, 112), ylabel="Accuracy (%)", title=f"{title} accuracy")
    figure.savefig(directory / "accuracy.png", dpi=160)
    plt.close(figure)

    figure, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    bars = axis.barh(list(timings), [value for _, value in timings.values()], color="#26657c")
    axis.bar_label(bars, [f"{value:.3f} ms (n={count})" for count, value in timings.values()], padding=4)
    axis.margins(x=0.35)
    axis.invert_yaxis()
    axis.set(xlabel="Mean SQLite execution and fetch time (ms)", title="Successful queries by category")
    figure.savefig(directory / "execution_time.png", dpi=160)
    plt.close(figure)
    print(f"Rendered graphs with Matplotlib {matplotlib.__version__}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-questions", action="store_true", help="Validate the inputs without running them.")
    parser.add_argument("--plots-only", action="store_true", help="Plot the previously recorded results.")
    args = parser.parse_args()

    cases = load_questions()
    print(f"{len(cases)} distinct questions, SHA-256 {hashlib.sha256(QUESTIONS.read_bytes()).hexdigest()}")
    if args.check_questions:
        return
    if args.plots_only:
        with RESULTS.open(encoding="utf-8", newline="") as source:
            results = list(csv.DictReader(source))
        for row in results:
            for field in ("sql_match", "execution_match", "rejection_match"):
                if row[field]:
                    row[field] = row[field] == "True"
            if row["execution_time_ms"]:
                row["execution_time_ms"] = float(row["execution_time_ms"])
        plot_results(results, print_summary(results))
        return

    with closing(connect_read_only()) as connection:
        results = [evaluate_case(case, connection) for case in cases]
    with RESULTS.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print_summary(results)


if __name__ == "__main__":
    main()
