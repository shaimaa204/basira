"""Auto-Insights: scan the data and surface what matters, without being asked.

Every candidate insight is computed here in Python, with its numbers and the SQL that
produced them. The LLM only chooses the most useful ones and phrases them; the grounding
check then makes sure no number was invented along the way.
"""
from dataclasses import dataclass, field

import pandas as pd

from basira.insights.common import complete_months, connect, data_window, fmt

RAMP_UP_MONTHS = 6


@dataclass
class Insight:
    id: str
    topic: str
    facts: list[str]
    score: float          # rough importance, used as a hint for the LLM
    sql: str = ""
    table: pd.DataFrame | None = field(default=None, repr=False)


def _peak_month(m: pd.DataFrame) -> Insight:
    m = m.copy()
    m["mom_pct"] = m["revenue"].pct_change() * 100
    peak = m.loc[m["revenue"].idxmax()]
    # the first months are the business ramping up: huge % jumps that mean nothing
    settled = m.iloc[RAMP_UP_MONTHS:]
    jump = settled.loc[settled["mom_pct"].idxmax()]
    return Insight(
        "peak_month", "revenue trend",
        [
            f"highest-revenue month: {peak.month:%Y-%m} with {fmt(peak.revenue)} BRL",
            f"biggest month-over-month jump after the first {RAMP_UP_MONTHS} months: {jump.month:%Y-%m}, revenue {jump.mom_pct:+.1f}% vs the month before",
        ],
        score=abs(jump.mom_pct) / 10,
        sql="monthly delivered revenue (sales view), complete months only",
        table=m[["month", "revenue", "orders", "mom_pct"]],
    )


def _yoy_growth(m: pd.DataFrame) -> Insight | None:
    last = m["month"].max()
    cur = m[(m["month"].dt.year == last.year) & (m["month"].dt.month <= last.month)]
    prev = m[(m["month"].dt.year == last.year - 1) & (m["month"].dt.month <= last.month)]
    if len(prev) != len(cur) or prev.empty:
        return None
    g = (cur.revenue.sum() / prev.revenue.sum() - 1) * 100
    go = (cur.orders.sum() / prev.orders.sum() - 1) * 100
    span = f"Jan-{last:%b}"
    return Insight(
        "yoy_growth", "growth",
        [
            f"revenue {span} {last.year}: {fmt(cur.revenue.sum())} BRL vs {fmt(prev.revenue.sum())} BRL in {span} {last.year - 1} ({g:+.1f}%)",
            f"delivered orders {span} {last.year}: {int(cur.orders.sum()):,} vs {int(prev.orders.sum()):,} ({go:+.1f}%)",
        ],
        score=abs(g) / 10,
        sql="monthly delivered revenue and orders, same months in both years",
    )


def _concentration(con) -> Insight:
    cat = con.execute(
        "SELECT category, SUM(price) AS revenue FROM sales WHERE order_status = 'delivered' "
        "AND category IS NOT NULL GROUP BY 1 ORDER BY 2 DESC"
    ).df()
    state = con.execute(
        "SELECT customer_state, SUM(price) AS revenue FROM sales WHERE order_status = 'delivered' "
        "GROUP BY 1 ORDER BY 2 DESC"
    ).df()
    top5 = cat.revenue.head(5).sum() / cat.revenue.sum() * 100
    top_state = state.iloc[0]
    st_share = top_state.revenue / state.revenue.sum() * 100
    return Insight(
        "concentration", "revenue concentration",
        [
            f"top 5 of {len(cat)} categories bring {top5:.1f}% of revenue",
            f"customers in {top_state.customer_state} bring {st_share:.1f}% of revenue",
        ],
        score=max(top5, st_share) / 15,
        table=cat.head(5),
    )


def _late_deliveries(con) -> Insight:
    late_pct = con.execute(
        """
        SELECT 100.0 * AVG(CASE WHEN order_delivered_customer_date > order_estimated_delivery_date THEN 1 ELSE 0 END)
        FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NOT NULL
        """
    ).fetchone()[0]
    late, ontime = con.execute(
        """
        SELECT AVG(r.review_score) FILTER (WHERE o.order_delivered_customer_date > o.order_estimated_delivery_date),
               AVG(r.review_score) FILTER (WHERE o.order_delivered_customer_date <= o.order_estimated_delivery_date)
        FROM orders o JOIN reviews r USING (order_id)
        WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
        """
    ).fetchone()
    return Insight(
        "late_reviews", "delivery and satisfaction",
        [
            f"{late_pct:.1f}% of delivered orders arrived after the estimated date",
            f"average review score: {late:.2f} for late orders vs {ontime:.2f} for on-time orders",
        ],
        score=(ontime - late) * 2,
    )


def _delivery_by_state(con) -> Insight:
    df = con.execute(
        """
        SELECT c.customer_state AS state, COUNT(*) AS orders,
               AVG(date_diff('day', o.order_purchase_timestamp, o.order_delivered_customer_date)) AS avg_days
        FROM orders o JOIN customers c USING (customer_id)
        WHERE o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL
        GROUP BY 1 HAVING COUNT(*) >= 500 ORDER BY avg_days DESC
        """
    ).df()
    slow, fast = df.iloc[0], df.iloc[-1]
    return Insight(
        "delivery_gap", "delivery speed",
        [
            f"slowest state (500+ orders): {slow.state}, {slow.avg_days:.1f} days on average",
            f"fastest state: {fast.state}, {fast.avg_days:.1f} days ({slow.avg_days / fast.avg_days:.1f}x faster than {slow.state})",
        ],
        score=slow.avg_days / fast.avg_days,
        table=df,
    )


def _category_movers(con, m: pd.DataFrame) -> Insight | None:
    last = m["month"].max()
    df = con.execute(
        f"""
        SELECT category,
               SUM(price) FILTER (WHERE year(order_purchase_timestamp) = {last.year}) AS cur,
               SUM(price) FILTER (WHERE year(order_purchase_timestamp) = {last.year - 1}) AS prev
        FROM sales
        WHERE order_status = 'delivered' AND month(order_purchase_timestamp) <= {last.month}
        AND category IS NOT NULL
        GROUP BY 1
        """
    ).df().fillna(0)
    df = df[df.prev >= 50_000]  # ignore tiny categories, where % changes are noise
    if df.empty:
        return None
    df["growth_pct"] = (df.cur / df.prev - 1) * 100
    up, down = df.loc[df.growth_pct.idxmax()], df.loc[df.growth_pct.idxmin()]
    span = f"Jan-{last:%b}"
    return Insight(
        "category_movers", "category growth",
        [
            f"fastest-growing category ({span} {last.year} vs {last.year - 1}, categories with 50,000+ BRL): {up.category} {up.growth_pct:+.1f}% ({fmt(up.prev)} -> {fmt(up.cur)} BRL)",
            (f"biggest decline: {down.category} {down.growth_pct:+.1f}%" if down.growth_pct < 0
             else f"none of them declined; slowest growth: {down.category} {down.growth_pct:+.1f}%")
            + f" ({fmt(down.prev)} -> {fmt(down.cur)} BRL)",
        ],
        score=max(abs(up.growth_pct), abs(down.growth_pct)) / 20,
    )


def _repeat_customers(con) -> Insight:
    pct = con.execute(
        """
        SELECT 100.0 * AVG(CASE WHEN n > 1 THEN 1 ELSE 0 END) FROM (
            SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS n
            FROM orders o JOIN customers c USING (customer_id)
            WHERE o.order_status = 'delivered' GROUP BY 1)
        """
    ).fetchone()[0]
    return Insight(
        "repeat_customers", "customer loyalty",
        [f"only {pct:.1f}% of customers placed more than one delivered order"],
        score=(100 - pct) / 15,
    )


def _freight(con) -> Insight:
    total = con.execute(
        "SELECT 100.0 * SUM(freight_value) / SUM(price) FROM sales WHERE order_status = 'delivered'"
    ).fetchone()[0]
    df = con.execute(
        """
        SELECT category, 100.0 * SUM(freight_value) / SUM(price) AS freight_pct
        FROM sales WHERE order_status = 'delivered'
        GROUP BY 1 HAVING COUNT(DISTINCT order_id) >= 500 ORDER BY freight_pct DESC
        """
    ).df()
    top = df.iloc[0]
    return Insight(
        "freight_burden", "shipping cost",
        [
            f"freight equals {total:.1f}% of item prices overall",
            f"highest freight burden (categories with 500+ orders): {top.category}, freight = {top.freight_pct:.1f}% of price",
        ],
        score=top.freight_pct / 15,
    )


def _payments(con) -> Insight:
    r = con.execute(
        """
        WITH p AS (SELECT p.* FROM payments p JOIN orders o USING (order_id) WHERE o.order_status = 'delivered')
        SELECT 100.0 * SUM(payment_value) FILTER (WHERE payment_type = 'credit_card') / SUM(payment_value),
               (SELECT 100.0 * AVG(CASE WHEN m > 1 THEN 1 ELSE 0 END)
                FROM (SELECT order_id, MAX(payment_installments) AS m FROM p GROUP BY 1))
        FROM p
        """
    ).fetchone()
    return Insight(
        "payments", "payments",
        [
            f"credit cards carry {r[0]:.1f}% of the money paid",
            f"{r[1]:.1f}% of delivered orders were paid in more than one installment",
        ],
        score=r[1] / 15,
    )


def candidate_insights() -> list[Insight]:
    con = connect()
    m = complete_months()
    found = [
        _peak_month(m), _yoy_growth(m), _concentration(con), _late_deliveries(con),
        _delivery_by_state(con), _category_movers(con, m), _repeat_customers(con),
        _freight(con), _payments(con),
    ]
    con.close()
    window = data_window()
    found.append(Insight(
        "data_window", "data coverage",
        [
            f"complete data runs from {window['first_complete_month']} to {window['last_complete_month']} "
            f"({window['complete_months']} months); orders after that are too few to compare",
        ],
        score=0.5,
    ))
    return [i for i in found if i is not None]


# ---------------------------------------------------------------- LLM selection + phrasing

INSIGHTS_SYSTEM = """You are Basira, an AI data analyst writing the opening briefing for an
e-commerce manager. You get candidate findings, each computed from the data.
{lang_rule}
Pick the {n} findings a manager would most want to know, and for each write:
- "title": a short headline (max 8 words),
- "text": one or two sentences: the finding, then why it matters or what to look at next.
Rules:
- Use ONLY numbers that appear in the candidate facts, copied exactly (you may round).
  Do not calculate anything new.
- Do not invent causes. You may suggest what to investigate.
Return {{"insights": [{{"id": "<candidate id>", "title": "...", "text": "..."}}]}}"""

LANG_RULE = {
    "ar": "Write titles and texts in Arabic (keep category names and state codes as they are).",
    "en": "Write titles and texts in English.",
}


def write_insights(language: str = "en", n: int = 5) -> list[dict]:
    """Return the top-n insights as dicts: id, title, text, facts, grounded."""
    from basira.grounding import ungrounded_numbers
    from basira.llm import chat_json

    candidates = candidate_insights()
    by_id = {c.id: c for c in candidates}
    all_facts = [f for c in candidates for f in c.facts]
    listing = "\n".join(
        f"- id={c.id} (topic: {c.topic}, importance hint {c.score:.1f}): " + " | ".join(c.facts)
        for c in sorted(candidates, key=lambda c: -c.score)
    )
    system = INSIGHTS_SYSTEM.format(lang_rule=LANG_RULE[language], n=n)
    prompt = f"Candidate findings:\n{listing}"

    for _attempt in range(2):
        picked = chat_json(system, prompt, effort="medium").get("insights", [])
        results, bad_numbers = [], []
        for item in picked[:n]:
            cand = by_id.get(item.get("id"))
            facts = cand.facts if cand else all_facts
            text = f"{item.get('title', '')} {item.get('text', '')}"
            bad = ungrounded_numbers(text, None, facts, "")
            bad_numbers += bad
            results.append({**item, "facts": facts, "grounded": not bad})
        if not bad_numbers:
            return results
        prompt += (
            f"\n\nYour previous answer used numbers not in the facts: {', '.join(bad_numbers)}. "
            "Rewrite using only numbers from the facts."
        )
    # Second attempt still had invented numbers: keep only the clean insights
    return [r for r in results if r["grounded"]]
