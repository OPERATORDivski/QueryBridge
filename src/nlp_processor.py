"""Extract a retrieval request using a small, explicit set of language rules."""

import re

from nltk.tokenize import RegexpTokenizer

from database.create_database import CITIES, DEPARTMENTS


SYNONYMS = {
    "employees": ("employee", "employees", "staff", "workers"),
    "salary": ("salary", "earning", "earnings", "pay", "income"),
    "department": ("department", "division"),
    "age": ("age", "years old"),
    "city": ("city", "location"),
    "name": ("name", "names"),
    "employee_id": ("employee_id", "employee id"),
    "joining_date": ("joining_date", "joining date"),
}
COMPARISONS = {
    "greater than": ">", "more than": ">", "above": ">",
    "less than": "<", "below": "<", "under": "<",
    "equal to": "=", "exactly": "=", "at least": ">=", "at most": "<=",
}
CATEGORIES = {
    "department": {name.casefold(): name for name in DEPARTMENTS},
    "city": {name.casefold(): name for name in CITIES},
}
COLUMN_PATTERN = "|".join(column for column in SYNONYMS if column != "employees")
ALIAS_TO_COLUMN = {
    alias: canonical for canonical, aliases in SYNONYMS.items() for alias in aliases
}
ALIAS_PATTERN = re.compile(
    r"\b(?:" + "|".join(sorted(ALIAS_TO_COLUMN, key=len, reverse=True)) + r")\b"
)
NUMBER_PATTERN = r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?"
# Match compound operators and complete numbers before individual punctuation.
TOKENIZER = RegexpTokenizer(
    rf"[0-9]+[a-z_][a-z_0-9]*|{NUMBER_PATTERN}|>=|<=|!=|<>|[a-z_][a-z_0-9]*|[^\s]"
)
COMPARISON_PATTERN = re.compile(r"(>=|<=|[<>=])\s+(.+)")
RETRIEVAL_PATTERN = re.compile(
    r"(?:show(?: me)?|list|display|get|find|retrieve|give me|"
    r"what (?:is|are)|which|who are)\s+(.+)"
)
AGE_COMPARISONS = {"older than": ">", "younger than": "<"}
COMPARISON_PHRASES = "|".join(COMPARISONS)
# Keep category connectors with the filter. 'From employees' still specifies
# the table for a column list. Bare comparisons must follow the employee noun.
FILTER_BOUNDARY = re.compile(
    r" (?:where |with |(?:who )?(?:have|are) "
    r"|(?=in |from (?!(?:all |the )?employees(?: |$))))"
    rf"|(?<=\bemployees) (?=(?:salary (?:is )?(?:(?:{COMPARISON_PHRASES})\b|[<>=])"
    r"|older than\b|younger than\b))"
)


def normalize_text(text):
    """Fold capitalization and reduce whitespace to single spaces."""
    return " ".join(text.casefold().split())


def tokenize(text):
    """Tokenize with NLTK's regular-expression tokenizer, which needs no corpora."""
    return TOKENIZER.tokenize(text)


def remove_punctuation(tokens):
    """Remove sentence endings while retaining operators and list separators."""
    end = len(tokens)
    while end and tokens[end - 1] in {".", "?", "!"}:
        end -= 1
    return tokens[:end]


def map_synonyms(tokens):
    """Map known phrases and column names without dropping comparison words."""
    return ALIAS_PATTERN.sub(
        lambda match: ALIAS_TO_COLUMN[match[0]], " ".join(tokens)
    ).split()


def recognize_intent(text):
    """Return the retrieval intent and the part of the request it applies to."""
    match = RETRIEVAL_PATTERN.fullmatch(text)
    if not match:
        raise ValueError("Unsupported intent. Start with a retrieval phrase such as 'show' or 'list'.")
    return "retrieve", match[1]


def identify_columns(text):
    """Read an explicit column list, or use ['*'] for an employee listing."""
    text = text.removeprefix("the ")
    if text in {"employees", "all employees"}:
        return ["*"]

    # Accept column lists on either side of the employee table reference.
    text = re.sub(r"^(?:all )?employees(?: ')? ", "", text)
    text = re.sub(r" (?:of|for|from) (?:all |the )?employees$", "", text)
    columns = re.split(r" , (?:and )?| and ", text)
    if any(column not in SYNONYMS or column == "employees" for column in columns):
        raise ValueError("Unknown or ambiguous requested columns.")
    if len(set(columns)) != len(columns):
        raise ValueError("A requested column appears more than once.")
    return columns


def extract_operator(text):
    """Read a comparison at the beginning of a condition and return its value text."""
    for phrase, operator in COMPARISONS.items():
        if text == phrase:
            return operator, ""
        if text.startswith(phrase + " "):
            return operator, text[len(phrase) + 1:]
    match = COMPARISON_PATTERN.fullmatch(text)
    if match:
        return match[1], match[2]
    return None, text


def extract_value(column, text):
    """Convert a whole number or look up a known department or city."""
    if column in CATEGORIES:
        if text not in CATEGORIES[column]:
            raise ValueError(f"Expected one known {column} value.")
        return CATEGORIES[column][text]

    if column == "salary":
        text = re.sub(r"^(?:inr|\u20b9) ", "", text)
    if not re.fullmatch(NUMBER_PATTERN, text) or "." in text:
        raise ValueError(f"Expected one whole number for {column}.")
    return int(text.replace(",", ""))


def identify_category_column(value):
    """Find the column for a city or department name used on its own."""
    matches = [column for column, values in CATEGORIES.items() if value in values]
    if len(matches) > 1:
        raise ValueError("Ambiguous category. Specify the city or department column.")
    return matches[0] if matches else None


def parse_condition(text):
    """Parse one comparison or a category after 'in' or 'from'."""
    if text.startswith(("in ", "from ")):
        category = text.split(" ", 1)[1]
        column = identify_category_column(category)
        if column:
            return column, "=", extract_value(column, category)
        if not category.startswith(("city ", "department ")):
            raise ValueError("Specify one known city or department after 'in' or 'from'.")
        text = category

    text = re.sub(r"^(?:a|an|the) ", "", text)
    for phrase, operator in AGE_COMPARISONS.items():
        if text == phrase or text.startswith(phrase + " "):
            value_text = text[len(phrase):].strip().removesuffix(" age")
            return "age", operator, extract_value("age", value_text)

    match = re.fullmatch(rf"({COLUMN_PATTERN})(?: is)?\s+(.+)", text)
    # The synonym pass maps 'years old' to 'age', including after a number.
    if not match and text.endswith(" age"):
        operator, value_text = extract_operator(text[:-4])
        return "age", operator or "=", extract_value("age", value_text)

    if not match:
        raise ValueError("Expected one condition with a column, or a known city or department after 'in'.")
    column, value_text = match.groups()
    if column not in {"salary", "age", *CATEGORIES}:
        raise ValueError("Filters are supported for salary, age, department, and city.")

    operator, value_text = extract_operator(value_text)
    if column in CATEGORIES:
        if operator not in {None, "="}:
            raise ValueError(f"Only equality is supported for {column}.")
        operator = "="
    elif operator is None:
        raise ValueError(f"Specify a comparison operator for {column}.")

    if column == "age":
        value_text = value_text.removesuffix(" age")
    return column, operator, extract_value(column, value_text)


def process_query(text):
    """Return a structured retrieval dictionary or raise ValueError with a reason."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Enter a non-empty question.")
    tokens = remove_punctuation(tokenize(normalize_text(text)))
    if {"not", "never", "without", "except", "!=", "<>"}.intersection(tokens):
        raise ValueError("Negation is unsupported.")
    if "or" in tokens or "between" in tokens:
        raise ValueError("Only one condition is supported.")

    intent, request = recognize_intent(" ".join(map_synonyms(tokens)))
    parts = FILTER_BOUNDARY.split(request, maxsplit=1)
    condition_column, operator, value = None, None, None
    category_column = identify_category_column(parts[0]) if len(parts) == 1 else None
    if category_column:
        # A standalone known category is shorthand for an employee filter.
        columns = ["*"]
        condition_column, operator = category_column, "="
        value = extract_value(category_column, parts[0])
    else:
        columns = identify_columns(parts[0])
    if len(parts) == 2:
        if re.search(r"\b(?:and|where|with)\b|(?<= )from\b", parts[1]):
            raise ValueError("Only one condition is supported.")
        condition_column, operator, value = parse_condition(parts[1])

    return {
        "intent": intent,
        "table": "employees",
        "requested_columns": columns,
        "condition_column": condition_column,
        "operator": operator,
        "value": value,
    }
