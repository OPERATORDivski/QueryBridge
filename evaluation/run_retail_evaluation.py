"""Evaluate the fixed retail question set against independently written SQL."""

import argparse
import csv
import hashlib
from collections import Counter
from contextlib import closing
from functools import partial
from pathlib import Path

from evaluation.run_evaluation import evaluate_case, normalize, plot_results, print_summary
from src.database import connect_read_only
from src.query_engine import build_query, run_query
from src.retail import RETAIL_PATH


DIRECTORY = Path(__file__).resolve().parent / "retail"
QUESTIONS = DIRECTORY / "questions.csv"
RESULTS = DIRECTORY / "results.csv"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-questions", action="store_true")
    mode.add_argument("--plots-only", action="store_true")
    args = parser.parse_args()

    with QUESTIONS.open(encoding="utf-8", newline="") as file:
        questions = list(csv.DictReader(file))
    if len({normalize(row["question"]) for row in questions}) != 30 or Counter(
        row["expected_behavior"] for row in questions
    ) != {"execute": 25, "reject": 5}:
        raise ValueError("Expected 25 valid and 5 rejection cases with distinct prompts.")
    print(f"30 distinct retail questions, SHA-256 {hashlib.sha256(QUESTIONS.read_bytes()).hexdigest()}")
    if args.check_questions:
        return

    if args.plots_only:
        with RESULTS.open(encoding="utf-8", newline="") as file:
            results = list(csv.DictReader(file))
        for row in results:
            for field in ("sql_match", "execution_match", "rejection_match"):
                if row[field]:
                    row[field] = row[field] == "True"
            if row["execution_time_ms"]:
                row["execution_time_ms"] = float(row["execution_time_ms"])
        plot_results(results, print_summary(results), DIRECTORY, "Online Retail evaluation")
        return

    build = partial(build_query, dataset="retail")
    execute = partial(run_query, dataset="retail")
    with closing(connect_read_only(RETAIL_PATH)) as reference:
        results = [
            evaluate_case(case, reference, build=build, execute=execute, ordered=True)
            for case in questions
        ]
    with RESULTS.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print_summary(results)


if __name__ == "__main__":
    main()
