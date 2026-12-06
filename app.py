"""Streamlit interface for QueryBridge's read-only employee database."""

import sqlite3
from contextlib import closing

import pandas as pd
import streamlit as st

from src.database import connect_read_only, get_schema
from src.query_engine import run_query
from src.query_execution import QueryExecutionError
from src.retail import PREVIEW_LIMIT, get_retail_countries, preview_retail
from src.retail_engine import run_retail_query


EXAMPLE_QUESTIONS = (
    "Show all employees",
    "Show employees from IT",
    "Show employees earning more than 50000",
    "Show employees with age above 30",
    "Show name and salary of employees",
)


def load_database_info():
    """Read the sidebar schema and current record counts."""
    schema = get_schema()
    with closing(connect_read_only()) as connection:
        employee_count, department_count = connection.execute(
            "SELECT COUNT(*), COUNT(DISTINCT department) FROM employees"
        ).fetchone()
    return schema, employee_count, department_count


def use_example(question):
    """Fill the question field when the user chooses a sidebar example."""
    st.session_state.question = question


def show_sidebar(schema):
    with st.sidebar:
        st.header("Database schema")
        if schema:
            for table, columns in schema.items():
                with st.expander(table, expanded=True):
                    for column, data_type in columns:
                        st.write(f"`{column}` · {data_type}")
        else:
            st.write("Schema unavailable.")

        st.header("Supported operations")
        st.write("List employees or choose columns. Filter by salary, age, department, or city.")

        st.header("Example questions")
        for question in EXAMPLE_QUESTIONS:
            st.button(question, key=f"example_{question}", on_click=use_example, args=(question,))

        st.header("Current limitations")
        st.write("One optional condition on the employees table. The parser supports common "
                 "phrasing and known categories. Joins, sorting, aggregates, and writes are unsupported.")


def show_result(result):
    st.header("Query results")
    st.code(result["sql"], language="sql")
    st.text(f"Bound parameters: {result['parameters']!r}")

    count, elapsed = st.columns(2)
    count.metric("Returned records", result["record_count"])
    elapsed.metric("Execution time", f"{result['execution_time_ms']:.3f} ms")

    frame = pd.DataFrame(result["rows"], columns=result["columns"])
    if frame.empty:
        st.info("No records matched this question.")
    st.dataframe(frame, hide_index=True)
    st.download_button(
        "Download results as CSV",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name="querybridge_results.csv",
        mime="text/csv",
        on_click="ignore",
    )


def show_retail_filters():
    try:
        countries = get_retail_countries()
        country = st.selectbox(
            "Country", [None, *countries],
            format_func=lambda value: value or "All countries", key="retail_country",
        )
        quantity = st.number_input("Minimum quantity (optional)", value=None, step=1)
        price = st.number_input("Maximum unit price in GBP (optional)", value=None, step=0.01)
        columns, rows = preview_retail(country, quantity, price)
    except sqlite3.Error:
        st.error("Retail database unavailable. Check that database/retail.db exists and can be read.")
        return
    st.write(f"{len(rows)} records shown")
    if not rows:
        st.info("No transactions matched these filters.")
    st.dataframe(pd.DataFrame(rows, columns=columns), hide_index=True)


def show_retail():
    st.header("Online Retail transactions")
    st.caption(f"Each query returns up to {PREVIEW_LIMIT} transaction rows in import order.")
    mode = st.radio("Retail query mode", ["Natural language", "Manual filters"], horizontal=True)
    if mode == "Manual filters":
        show_retail_filters()
        return

    st.caption("Examples: Show orders from France. List SKU and price where quantity is below 0.")
    with st.form("retail_nlp_query"):
        question = st.text_input("Ask about Online Retail", key="retail_question")
        submitted = st.form_submit_button("Generate SQL and Execute", type="primary")
    if submitted:
        st.session_state.pop("retail_result", None)
        try:
            st.session_state.retail_result = run_retail_query(question)
        except (ValueError, QueryExecutionError) as error:
            st.error(str(error))
    if "retail_result" in st.session_state:
        show_result(st.session_state.retail_result)


def show_employees():
    st.write("Ask a question about a fictional employee dataset. QueryBridge uses language "
             "rules to build a SQL query and show the matching records.")

    try:
        schema, employee_count, department_count = load_database_info()
    except sqlite3.Error:
        show_sidebar({})
        st.error("Database unavailable. Check that database/company.db exists and can be read.")
        return

    show_sidebar(schema)
    st.success("Database connected in read-only mode.")
    employees, departments = st.columns(2)
    employees.metric("Employees", employee_count)
    departments.metric("Departments", department_count)

    with st.form("employee_query"):
        question = st.text_input("Ask a question", placeholder=EXAMPLE_QUESTIONS[0], key="question")
        submitted = st.form_submit_button("Generate SQL and Execute", type="primary")

    if submitted:
        st.session_state.pop("query_result", None)
        try:
            st.session_state.query_result = run_query(question)
            st.session_state.result_question = question.strip()
        except (ValueError, QueryExecutionError) as error:
            st.error(str(error))

    if "query_result" in st.session_state:
        st.text(f"Question: {st.session_state.result_question}")
        show_result(st.session_state.query_result)


def main():
    st.set_page_config(page_title="QueryBridge")
    st.title("QueryBridge")
    st.subheader("Natural Language to SQL Query Generation Using NLP")
    dataset = st.sidebar.selectbox("Dataset", ["Employees", "Online Retail"])
    if dataset == "Online Retail":
        show_retail()
    else:
        show_employees()


if __name__ == "__main__":
    main()
