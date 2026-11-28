"""Root Cause Analysis: explain why a metric changed between two months.

Two decompositions, both exact (the parts add up to the total change):

1. Volume vs value: revenue = orders x average order value, so
       change = (orders_cur - orders_prev) x aov_prev     <- volume effect
              + (aov_cur - aov_prev) x orders_cur         <- value effect
2. Segments: for each dimension (category, customer state, seller state), the change of
   each segment; segment changes sum to the total change. The dimension where a few
   segments explain most of the movement is the most informative one.
"""
from dataclasses import dataclass

import pandas as pd

from basira.insights.common import complete_months, connect, fmt

DIMENSIONS = {
    "category": "category",
    "customer state": "customer_state",
    "seller state": "seller_state",
}
TOP_SEGMENTS = 3


@dataclass
class RootCauseResult:
    metric: str
    period: str
    baseline: str
    facts: list[str]
    table: pd.DataFrame
    ok: bool = True


def _month_bounds(period: str) -> tuple[str, str]:
    start = pd.Timestamp(period + "-01")
    return start.strftime("%Y-%m-%d"), (start + pd.offsets.MonthBegin(1)).strftime("%Y-%m-%d")


def _segment_values(con, column: str, metric: str, period: str) -> pd.Series:
    lo, hi = _month_bounds(period)
    value = "SUM(price)" if metric == "revenue" else "COUNT(DISTINCT order_id)"
    df = con.execute(
        f"""
        SELECT COALESCE(CAST({column} AS VARCHAR), 'unknown') AS segment, {value} AS v
        FROM sales
        WHERE order_status = 'delivered'
          AND order_purchase_timestamp >= '{lo}' AND order_purchase_timestamp < '{hi}'
        GROUP BY 1
        """
    ).df()
    return df.set_index("segment")["v"]


def resolve_periods(period: str | None, compare: str = "previous_month") -> tuple[str, str, str]:
    """Return (period, baseline, warning). Periods outside the complete window are refused."""
    months = complete_months()["month"].dt.strftime("%Y-%m").tolist()
    period = period or months[-1]
    if period not in months:
        return period, "", (
            f"{period} is outside the complete data ({months[0]} to {months[-1]}), "
            "so a comparison would be misleading."
        )
    p = pd.Timestamp(period + "-01")
    base = p - (pd.DateOffset(years=1) if compare == "same_month_last_year" else pd.DateOffset(months=1))
    baseline = base.strftime("%Y-%m")
    if baseline not in months:
        return period, baseline, (
            f"the comparison month {baseline} is outside the complete data ({months[0]} to {months[-1]})."
        )
    return period, baseline, ""


def explain_change(metric: str = "revenue", period: str | None = None,
                   compare: str = "previous_month") -> RootCauseResult:
    metric = metric if metric in ("revenue", "orders") else "revenue"
    period, baseline, warning = resolve_periods(period, compare)
    if warning:
        return RootCauseResult(metric, period, baseline, [f"cannot analyse: {warning}"], pd.DataFrame(), ok=False)

    m = complete_months().set_index(complete_months()["month"].dt.strftime("%Y-%m"))
    cur, prev = m.loc[period], m.loc[baseline]
    total_cur, total_prev = float(cur[metric]), float(prev[metric])
    delta = total_cur - total_prev
    direction = "increased" if delta > 0 else "decreased"
    unit = " BRL" if metric == "revenue" else " orders"
    d = 2 if metric == "revenue" else 0  # decimals: money vs counts
    facts = [
        f"{metric} {direction} from {fmt(total_prev, d)}{unit} in {baseline} to {fmt(total_cur, d)}{unit} "
        f"in {period}: a change of {fmt(delta, d)}{unit} ({delta / total_prev * 100:+.1f}%)",
    ]

    if metric == "revenue":
        aov_prev, aov_cur = prev.revenue / prev.orders, cur.revenue / cur.orders
        volume = (cur.orders - prev.orders) * aov_prev
        value = (aov_cur - aov_prev) * cur.orders
        facts += [
            f"orders went from {int(prev.orders):,} to {int(cur.orders):,} "
            f"({(cur.orders / prev.orders - 1) * 100:+.1f}%); this volume effect explains {fmt(volume)} BRL "
            f"({volume / delta * 100:.0f}% of the change)",
            f"average order value went from {fmt(aov_prev)} to {fmt(aov_cur)} BRL; this value effect explains "
            f"{fmt(value)} BRL ({value / delta * 100:.0f}% of the change)",
        ]

    con = connect()
    rows, best_dim, best_conc = [], None, -1.0
    for label, column in DIMENSIONS.items():
        seg = pd.concat(
            [_segment_values(con, column, metric, baseline).rename("prev"),
             _segment_values(con, column, metric, period).rename("cur")], axis=1
        ).fillna(0)
        seg["change"] = seg["cur"] - seg["prev"]
        seg["share_of_change_pct"] = seg["change"] / delta * 100
        # concentration: how much of the total movement the top segments explain
        movement = seg["change"].abs().sum()
        drivers = seg.sort_values("change", ascending=delta < 0).head(TOP_SEGMENTS)
        conc = drivers["change"].abs().sum() / movement if movement else 0
        if conc > best_conc:
            best_dim, best_conc = label, conc
        offset = seg.sort_values("change", ascending=delta > 0).head(1)
        for name, r in drivers.iterrows():
            rows.append({"dimension": label, "segment": name, "role": "driver", **r.to_dict()})
        for name, r in offset.iterrows():
            if (r["change"] > 0) != (delta > 0) and r["change"] != 0:
                rows.append({"dimension": label, "segment": name, "role": "offset", **r.to_dict()})
    con.close()

    table = pd.DataFrame(rows)
    for label in DIMENSIONS:
        dec = d
        rows_d = table[(table.dimension == label) & (table.role == "driver")]
        parts = ", ".join(f"{r.segment} {fmt(r.change, dec)}{unit} ({r.share_of_change_pct:.0f}%)" for r in rows_d.itertuples())
        facts.append(f"by {label}, biggest contributors to the change: {parts}")
        o = table[(table.dimension == label) & (table.role == "offset")]
        for r in o.itertuples():
            facts.append(f"by {label}, moving against the trend: {r.segment} {fmt(r.change, dec)}{unit}")
    facts.append(
        f"the change is most concentrated by {best_dim}: its top {TOP_SEGMENTS} segments account for "
        f"{best_conc * 100:.0f}% of all segment movement"
    )
    return RootCauseResult(metric, period, baseline, facts, table)
