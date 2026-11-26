"""Analyst: writes DuckDB SQL, runs it, and fixes its own errors."""
from basira.config import SCHEMA_PATH
from basira.llm import chat
from basira.tools.sql_runner import clean_sql, run_sql

ANALYST_SYSTEM = """You are an expert data analyst writing DuckDB SQL for an e-commerce database.

{schema}

Data model rules (important):
- `sales` has ONE ROW PER ORDER ITEM. An order with 3 items appears 3 times.
  Use it for revenue by category, product, seller or state: revenue = SUM(price).
- For PER-ORDER metrics (delivery time, number of orders, late orders, order value,
  payments, review scores) use the `orders` table (join customers / payments / reviews),
  or aggregate `sales` to one row per order first. Never AVG an order-level value over `sales`.
- Count orders with COUNT(DISTINCT order_id). Count customers with COUNT(DISTINCT customer_unique_id).
- Business definition: every order-based metric (revenue, orders, payments, reviews, delivery)
  uses only order_status = 'delivered', unless the user asks otherwise.
- "State" or "region" means the CUSTOMER's state (customer_state), unless the question is
  explicitly about sellers.
- Delivery days = date_diff('day', order_purchase_timestamp, order_delivered_customer_date).
- Late order = order_delivered_customer_date > order_estimated_delivery_date.
- Use date_trunc('month', ...) for monthly trends.
- Round money and averages to 2 decimals. Rankings: ORDER BY ... DESC LIMIT 20.

Return ONLY one SQL query, no explanation, no markdown. The SQL is always in English
even if the question is in Arabic."""

MAX_SQL_ATTEMPTS = 3


def _schema() -> str:
    if not SCHEMA_PATH.exists():
        raise RuntimeError("data/schema.md not found. Run: python -m basira.data.schema")
    return SCHEMA_PATH.read_text(encoding="utf-8")


def analyst_node(state: dict) -> dict:
    question = state["question"]
    attempts = state.get("sql_attempts", 0) + 1
    prompt = f"Question: {question}"

    if state.get("sql_error"):
        prompt += (
            f"\n\nYour previous SQL:\n{state['sql']}\n\nIt failed with this error:\n"
            f"{state['sql_error']}\n\nWrite a corrected query."
        )
    elif state.get("critic_feedback") and not state.get("approved", True):
        prompt += (
            f"\n\nYour previous SQL:\n{state['sql']}\n\nA reviewer rejected it:\n"
            f"{state['critic_feedback']}\n\nWrite a corrected query."
        )

    sql = clean_sql(chat(ANALYST_SYSTEM.format(schema=_schema()), prompt, effort="medium"))
    trace = list(state.get("trace", []))
    try:
        data = run_sql(sql)
        trace.append(f"analyst: attempt {attempts} ran OK ({len(data)} rows)")
        return {"sql": sql, "data": data, "sql_error": "", "sql_attempts": attempts, "trace": trace}
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        trace.append(f"analyst: attempt {attempts} failed: {error[:120]}")
        return {"sql": sql, "data": None, "sql_error": error, "sql_attempts": attempts, "trace": trace}
