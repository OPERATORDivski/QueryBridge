"""Retail vocabulary and grammar built on QueryBridge's rule-based NLP tools."""

import re

from src.nlp_processor import (
    NUMBER_PATTERN, extract_operator, normalize_text, recognize_intent, remove_punctuation, tokenize,
)
from src.retail import get_retail_countries


TABLE = "retail_transactions"
RETAIL_ALIASES = {
    TABLE: ("retail transactions", "online retail", "transactions", "transaction", "sales", "orders", "order"),
    "invoice_no": ("invoice number", "invoice no", "invoice id", "invoiceno", "invoice"),
    "stock_code": ("stock code", "stockcode", "product code", "sku"),
    "description": ("product description", "item description", "descriptions", "product name"),
    "quantity": ("quantities", "units sold", "units", "qty"),
    "invoice_date": ("invoice date", "invoicedate", "transaction date", "order date", "date"),
    "unit_price": ("unit price", "unitprice", "price per unit", "sales price", "price", "prices"),
    "customer_id": ("customer id", "customer number", "customerid", "customer"),
    "country": ("countries", "market"),
}
ALIAS_LOOKUP = {
    alias: column for column, aliases in RETAIL_ALIASES.items() for alias in aliases
}
ALIAS_PATTERN = re.compile(
    r"\b(?:" + "|".join(sorted(ALIAS_LOOKUP, key=len, reverse=True)) + r")\b"
)
TABLE_NAMES = "|".join((TABLE, *RETAIL_ALIASES[TABLE]))
FILTER_BOUNDARY = re.compile(rf" (?:where |with |(?=in |from (?!(?:the )?(?:{TABLE_NAMES})\b)))")


def retail_columns(text):
    text = text.removeprefix("the ")
    if text in {TABLE, f"all {TABLE}"}:
        return ["*"]
    text = re.sub(rf" (?:of|from|for) (?:the )?{TABLE}$", "", text)
    columns = re.split(r" , (?:and )?| and ", text)
    if any(column not in RETAIL_ALIASES or column == TABLE for column in columns):
        raise ValueError("Unknown or ambiguous requested retail columns.")
    return columns


def retail_condition(text, db_path):
    if text.startswith(("in ", "from ")):
        text = "country " + text.split(" ", 1)[1]
    column, _, argument = text.partition(" ")
    if column not in {"country", "invoice_no", "stock_code", "customer_id", "quantity", "unit_price"}:
        raise ValueError("Specify one supported retail filter column.")
    operator, value = extract_operator(argument.removeprefix("is "))

    if column in {"quantity", "unit_price"}:
        if operator is None:
            raise ValueError(f"Specify a comparison operator for {column}.")
        if column == "unit_price":
            value = re.sub(r"^(?:gbp|\u00a3) ", "", value)
        if not re.fullmatch(NUMBER_PATTERN, value) or (column == "quantity" and "." in value):
            raise ValueError(f"Expected one valid numeric value for {column}.")
        number = value.replace(",", "")
        return column, operator, int(number) if column == "quantity" else float(number)

    if operator not in {None, "="}:
        raise ValueError(f"Only equality is supported for {column}.")
    if column == "country":
        countries = {country.casefold(): country for country in get_retail_countries(db_path)}
        if value not in countries:
            raise ValueError("Specify one country label from the retail database.")
        return column, "=", countries[value]
    if not re.fullmatch(r"[a-z0-9]+", value):
        raise ValueError(f"Expected one alphanumeric identifier for {column}.")
    return column, "=", value.upper()


def process_retail_query(question, db_path):
    """Return the shared structured request for a retail retrieval question."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Enter a non-empty question.")
    tokens = remove_punctuation(tokenize(normalize_text(question)))
    if {"not", "without", "except", "!=", "<>"}.intersection(tokens):
        raise ValueError("Negation is unsupported.")
    if {"or", "between"}.intersection(tokens):
        raise ValueError("Only one condition is supported.")

    intent, request = recognize_intent(" ".join(tokens))
    # Resolve aliases in the projection and condition column only. A literal
    # country or product code must never be rewritten as a column synonym.
    if request.startswith(("from ", "in ")):
        # In retail mode the table is implicit in a standalone country filter.
        parts = [TABLE, request]
    else:
        parts = FILTER_BOUNDARY.split(request, maxsplit=1)
    projection = ALIAS_PATTERN.sub(lambda match: ALIAS_LOOKUP[match[0]], parts[0])
    columns = retail_columns(projection)
    column, operator, value = None, None, None
    if len(parts) == 2:
        condition = parts[1]
        if re.search(r"\b(?:and|with|where)\b", condition):
            raise ValueError("Only one condition is supported.")
        if not condition.startswith(("in ", "from ")):
            aliases = ALIAS_PATTERN.match(condition)
            if aliases:
                condition = ALIAS_LOOKUP[aliases[0]] + condition[aliases.end():]
        column, operator, value = retail_condition(condition, db_path)
    return {
        "intent": intent, "table": TABLE, "requested_columns": columns,
        "condition_column": column, "operator": operator, "value": value,
    }
