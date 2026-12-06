"""Run QueryBridge as a simple interactive command-line application."""

from src.query_engine import QueryExecutionError, run_query


def main():
    """Prompt for questions until the user exits."""
    print("QueryBridge | Ask about employees. Type exit to quit.")
    while True:
        try:
            question = input("\nQuestion: ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.strip().casefold() == "exit":
            break

        try:
            result = run_query(question)
        except (ValueError, QueryExecutionError) as error:
            print(f"Error: {error}")
            continue

        print(f"SQL: {result['sql']}")
        print(f"Parameters: {result['parameters']}")
        print("\t".join(result["columns"]))
        for row in result["rows"]:
            print("\t".join(str(value) for value in row))
        if not result["rows"]:
            print("No records found.")
        print(f"{result['record_count']} record(s) in {result['execution_time_ms']:.3f} ms")


if __name__ == "__main__":
    main()
