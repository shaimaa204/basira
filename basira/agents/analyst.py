"""Phase 1 analyst: question -> SQL -> run (with self-correction) -> explanation."""
from dataclasses import dataclass, field

import pandas as pd

from basira.config import SCHEMA_PATH
from basira.llm import chat
from basira.tools.sql_runner import clean_sql, run_sql

MAX_ATTEMPTS = 3
PREVIEW_ROWS = 30

SQL_SYSTEM = """You are an expert data analyst writing DuckDB SQL for an e-commerce database.

{schema}

Rules:
- Return ONLY one SQL query, no explanation, no markdown.
- Use only the tables and columns listed above.
- Prefer the `sales` view for revenue, categories, states and sellers.
- Revenue = SUM(price). Count orders with COUNT(DISTINCT order_id).
- Unless the user asks otherwise, consider only order_status = 'delivered' for revenue.
- Use date_trunc('month', order_purchase_timestamp) for monthly trends.
- Round money to 2 decimals and add ORDER BY and LIMIT 20 for rankings.
- The user may write in Arabic or English; the SQL is always in English.
"""

EXPLAIN_SYSTEM = """You are Basira, an AI data analyst. Explain the query result to a business user.
- Answer in the SAME language as the question (Arabic question -> Arabic answer).
- Lead with the direct answer, then 2-4 short bullet points of insight.
- Use ONLY numbers that appear in the result table. Never invent numbers.
- Currency is Brazilian Real (BRL).
"""


@dataclass
class AnalystResult:
    question: str
    sql: str = ""
    data: pd.DataFrame | None = None
    answer: str = ""
    attempts: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.data is not None


def _load_schema() -> str:
    if not SCHEMA_PATH.exists():
        raise RuntimeError("data/schema.md not found. Run: python -m basira.data.schema")
    return SCHEMA_PATH.read_text(encoding="utf-8")


def ask(question: str) -> AnalystResult:
    result = AnalystResult(question=question)
    system = SQL_SYSTEM.format(schema=_load_schema())
    prompt = f"Question: {question}"

    for attempt in range(1, MAX_ATTEMPTS + 1):
        result.attempts = attempt
        sql = clean_sql(chat(system, prompt))
        result.sql = sql
        try:
            result.data = run_sql(sql)
            break
        except Exception as exc:  # feed the error back so the LLM can fix its SQL
            error = f"{type(exc).__name__}: {exc}"
            result.errors.append(error)
            prompt = (
                f"Question: {question}\n\nYour previous SQL:\n{sql}\n\n"
                f"It failed with this error:\n{error}\n\nWrite a corrected query."
            )

    if not result.ok:
        result.answer = "I could not answer this question after several attempts."
        return result

    preview = result.data.head(PREVIEW_ROWS).to_markdown(index=False)
    result.answer = chat(
        EXPLAIN_SYSTEM,
        f"Question: {question}\n\nSQL used:\n{result.sql}\n\n"
        f"Result ({len(result.data)} rows, first {PREVIEW_ROWS} shown):\n{preview}",
    )
    return result
