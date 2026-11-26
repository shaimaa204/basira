"""Critic: checks the query and its result before anything reaches the user.

Two layers:
1. Rule checks in code (cheap, deterministic): empty results, averaging
   order-level values over the item-level `sales` view, all-NULL columns.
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


def rule_checks(sql: str, data) -> str:
    """Return a problem description, or '' if the rules pass."""
    if data is None:
        return ""
    if len(data) == 0:
        return "The query returned no rows. Check the filters, joins and spelling of values."
    if data.shape[1] and data.isna().all().any():
        empty = [c for c in data.columns if data[c].isna().all()]
        return f"These columns are entirely NULL: {empty}. Check the joins and column names."

    low = sql.lower()
    uses_sales = re.search(r"\bfrom\s+sales\b|\bjoin\s+sales\b", low)
    for match in re.finditer(r"avg\s*\(", low):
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

    problem = rule_checks(sql, data)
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
