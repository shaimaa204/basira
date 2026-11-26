"""Run SQL written by the LLM safely: read-only, SELECT queries only."""
import re

import duckdb
import pandas as pd

from basira.config import DB_PATH

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|export|install|load|pragma|call)\b",
    re.IGNORECASE,
)


class UnsafeQueryError(ValueError):
    pass


def clean_sql(text: str) -> str:
    """Strip markdown fences and trailing semicolons the LLM may add."""
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1)
    return text.strip().rstrip(";").strip()


def check_safe(sql: str) -> None:
    first_word = sql.lstrip("( \n\t").split(None, 1)[0].lower() if sql.strip() else ""
    if first_word not in ("select", "with"):
        raise UnsafeQueryError("Only SELECT queries are allowed.")
    if ";" in sql:
        raise UnsafeQueryError("Only one statement is allowed.")
    if FORBIDDEN.search(sql):
        raise UnsafeQueryError("The query contains a forbidden keyword.")


def run_sql(sql: str) -> pd.DataFrame:
    sql = clean_sql(sql)
    check_safe(sql)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()
