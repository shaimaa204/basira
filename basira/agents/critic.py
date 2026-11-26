"""Critic: checks the query and its result before anything reaches the user.

Two layers:
1. Rule checks in code (cheap, deterministic): empty results, all-NULL columns,
   missing delivered-orders filter, a percentage of exactly 0% or 100%, and averaging
   order-level values over the item-level `sales` view.
2. An LLM review: does this SQL actually answer this question?
"""
import re

from basira.llm import chat_json

MAX_CRITIC_ROUNDS = 2

ORDER_LEVEL_COLUMNS = (
    "order_purchase_timestamp",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
    "review_score",
    "payment_value",
)

CRITIC_SYSTEM = """You are a senior data analyst reviewing a junior's SQL before it reaches a client.

The team's agreed rules (the junior is RIGHT to follow them, never reject for them):
- Order-based metrics use only order_status = 'delivered' unless the user asks otherwise.
- "State" means the customer's state unless the question is about sellers.
- Revenue = SUM(price) over the `sales` view. Money and averages rounded to 2 decimals.
- Returning more rows than asked (e.g. a top-20 list for a "which one" question) is fine.

Reject ONLY when you are confident the result is WRONG, for example:
- an order-level value (delivery time, review score, payment) averaged over the item-level
  `sales` view, which has one row per order ITEM;
- the wrong metric, the wrong table, a missing or wrong filter that changes the answer;
- the result does not answer what was asked.
Do NOT reject for style, naming, formatting, rounding, extra columns, or a different but
equivalent way of writing the query. When in doubt, approve.

Return {"approved": true} or
{"approved": false, "issue": "<one or two sentences: what is wrong and how to fix it>"}."""


ORDER_TABLES = re.compile(r"\b(?:from|join)\s+(?:sales|orders|payments|reviews|order_items)\b")
STATUS_WORDS = re.compile(
    r"cancel|status|all orders|shipped|invoiced|unavailable|ملغ|انلغ|إلغاء|الغاء|حالة|كل الطلبات",
    re.IGNORECASE,
)
PERCENT_WORDS = re.compile(r"percent|percentage|share|proportion|ratio|rate|نسبة|نسبه", re.IGNORECASE)
PERCENT_COLUMN = re.compile(r"pct|percent|share|ratio|rate", re.IGNORECASE)


def _degenerate_percentage(data, question: str) -> bool:
    """A single percentage of exactly 0% or 100% almost always means the filter was applied
    to the denominator too (e.g. a WHERE clause before computing the ratio)."""
    if len(data) != 1:
        return False
    numeric = [c for c in data.columns if str(data[c].dtype)[:3] in ("int", "flo")]
    pct_cols = [c for c in numeric if PERCENT_COLUMN.search(str(c))]
    if not pct_cols and PERCENT_WORDS.search(question) and len(numeric) == 1:
        pct_cols = numeric
    for col in pct_cols:
        value = float(data[col].iloc[0])
        if value in (0.0, 100.0) or ("ratio" in str(col).lower() and value == 1.0):
            return True
    return False


def rule_checks(sql: str, data, question: str = "") -> str:
    """Return a problem description, or '' if the rules pass."""
    if data is None:
        return ""
    if len(data) == 0:
        return "The query returned no rows. Check the filters, joins and spelling of values."
    if data.shape[1] and data.isna().all().any():
        empty = [c for c in data.columns if data[c].isna().all()]
        return f"These columns are entirely NULL: {empty}. Check the joins and column names."

    low = sql.lower()
    if ORDER_TABLES.search(low) and "order_status" not in low and not STATUS_WORDS.search(question):
        return (
            "Business rule: order-based metrics count only delivered orders. Add "
            "order_status = 'delivered' (join `orders` if the table has no status column)."
        )
    if _degenerate_percentage(data, question):
        return (
            "The percentage is exactly 0% or 100%, which usually means the condition was applied "
            "to the denominator too. Compute it over all rows, e.g. "
            "100.0 * AVG(CASE WHEN <condition> THEN 1 ELSE 0 END)."
        )

    uses_sales = re.search(r"\bfrom\s+sales\b|\bjoin\s+sales\b", low)
    # Fine if the query first reduces `sales` to one row per order
    dedupes = re.search(r"select\s+distinct\b[^()]*?\border_id\b", low) or re.search(
        r"group\s+by\s+(?:\w+\.)?order_id\b", low
    )
    for match in ([] if dedupes else re.finditer(r"avg\s*\(", low)):
        avg_expr = low[match.end(): match.end() + 200]
        if uses_sales and any(col in avg_expr for col in ORDER_LEVEL_COLUMNS):
            return (
                "AVG of an order-level value over the `sales` view counts orders with many "
                "items several times. Compute it on the `orders` table (one row per order)."
            )
    return ""


def critic_node(state: dict) -> dict:
    rounds = state.get("critic_rounds", 0) + 1
    sql, data = state["sql"], state.get("data")
    trace = list(state.get("trace", []))

    problem = rule_checks(sql, data, state["question"])
    source = "rule"
    if not problem:
        preview = data.head(15).to_markdown(index=False) if data is not None else "(none)"
        verdict = chat_json(
            CRITIC_SYSTEM,
            f"Question: {state['question']}\n\nSQL:\n{sql}\n\nResult preview "
            f"({0 if data is None else len(data)} rows):\n{preview}",
            effort="medium",
        )
        if verdict.get("approved") is False:
            problem = verdict.get("issue") or "The reviewer rejected the query."
            source = "llm"

    if problem:
        trace.append(f"critic: round {rounds} REJECTED ({source}): {problem[:140]}")
        return {"approved": False, "critic_feedback": problem, "critic_rounds": rounds, "trace": trace}
    trace.append(f"critic: round {rounds} approved")
    return {"approved": True, "critic_feedback": "", "critic_rounds": rounds, "trace": trace}
