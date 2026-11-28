"""Shared helpers for the analysis modules: database access and the analysis window.

The Olist data has sparse months at both ends (a few orders in late 2016, and the data
stops on 2018-10-17). Comparing against those months produces fake "collapses", so every
analysis only uses the run of complete months.
"""
import duckdb
import pandas as pd

from basira.config import DB_PATH

MIN_SHARE_OF_MEDIAN = 0.15 # a month with fewer delivered orders than this is incomplete


def connect():
    return duckdb.connect(str(DB_PATH), read_only=True)


def monthly(con=None) -> pd.DataFrame:
    """Delivered revenue, orders and items per purchase month (all months)."""
    own = con is None
    con = con or connect()
    df = con.execute(
        """
        SELECT date_trunc('month', order_purchase_timestamp) AS month,
               SUM(price) AS revenue,
               COUNT(DISTINCT order_id) AS orders,
               COUNT(*) AS items
        FROM sales
        WHERE order_status = 'delivered'
        GROUP BY 1 ORDER BY 1
        """
    ).df()
    if own:
        con.close()
    df["month"] = pd.to_datetime(df["month"])
    return df


def complete_months(df: pd.DataFrame | None = None) -> pd.DataFrame:
    """The longest run of consecutive complete months."""
    df = monthly() if df is None else df
    ok = df["orders"] >= MIN_SHARE_OF_MEDIAN * df["orders"].median()
    full = pd.date_range(df["month"].min(), df["month"].max(), freq="MS")
    flags = pd.Series(False, index=full)
    flags[df.loc[ok, "month"]] = True
    best, run = (None, None), None
    for month, good in flags.items():
        if good:
            run = (run[0], month) if run else (month, month)
            if best[0] is None or (run[1] - run[0]) > (best[1] - best[0]):
                best = run
        else:
            run = None
    start, end = best
    return df[(df["month"] >= start) & (df["month"] <= end)].reset_index(drop=True)


def data_window() -> dict:
    """Facts about the coverage of the data, for reports and warnings."""
    con = connect()
    last = con.execute("SELECT MAX(order_purchase_timestamp) FROM orders").fetchone()[0]
    con.close()
    comp = complete_months()
    return {
        "first_complete_month": comp["month"].min().strftime("%Y-%m"),
        "last_complete_month": comp["month"].max().strftime("%Y-%m"),
        "last_order_date": pd.Timestamp(last).strftime("%Y-%m-%d"),
        "complete_months": len(comp),
    }


def fmt(x: float, decimals: int = 2) -> str:
    return f"{x:,.{decimals}f}"
