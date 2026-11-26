"""Compute the numbers a report usually needs, in code, so the LLM never does arithmetic.

Totals, shares, first-vs-last change and max/min ratios are calculated here and
handed to the reporter as ready-made facts.
"""
import pandas as pd

NON_ADDITIVE = ("avg", "mean", "average", "rate", "pct", "percent", "share", "ratio", "score", "days", "median")


def _fmt(x: float) -> str:
    if abs(x) >= 100:
        return f"{x:,.2f}"
    return f"{x:.2f}"


def _label_column(df: pd.DataFrame) -> str | None:
    for col in df.columns:
        if not pd.api.types.is_numeric_dtype(df[col]):
            return col
    return None


def compute_facts(df: pd.DataFrame | None, max_share_rows: int = 25) -> list[str]:
    if df is None or df.empty:
        return []
    facts = [f"rows in result: {len(df)}"] if len(df) > 1 else []
    numeric = [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]
    label = _label_column(df)
    is_time = label is not None and pd.api.types.is_datetime64_any_dtype(df[label])

    def name(i: int) -> str:
        if label is None:
            return f"row {i + 1}"
        value = df[label].iloc[i]
        return str(value)[:10] if is_time else str(value)

    for col in numeric:
        s = df[col].astype(float)
        if s.isna().all() or len(s) < 2:
            continue
        total = s.sum()
        imax, imin = int(s.values.argmax()), int(s.values.argmin())
        # Averages, rates and scores cannot be added up or turned into shares
        additive = not any(w in col.lower() for w in NON_ADDITIVE)
        if additive:
            facts.append(f"{col}: total of all rows = {_fmt(total)}")
        facts.append(f"{col}: average across rows = {_fmt(s.mean())}")
        facts.append(f"{col}: highest = {_fmt(s.iloc[imax])} ({name(imax)})")
        facts.append(f"{col}: lowest = {_fmt(s.iloc[imin])} ({name(imin)})")
        if s.iloc[imin] > 0:
            facts.append(f"{col}: highest is {s.iloc[imax] / s.iloc[imin]:.1f}x the lowest")
        if is_time:
            first, last = s.iloc[0], s.iloc[-1]
            facts.append(
                f"{col}: from {name(0)} to {name(len(s) - 1)} changed by {_fmt(last - first)}"
                + (f" ({(last - first) / first * 100:+.1f}%, {last / first:.1f}x)" if first else "")
            )
        elif additive and total > 0 and (s >= 0).all() and len(s) <= max_share_rows:
            shares = ", ".join(f"{name(i)} {v / total * 100:.1f}%" for i, v in enumerate(s))
            facts.append(f"{col}: share of the result total -> {shares}")
            if len(s) >= 3:
                facts.append(
                    f"{col}: top 3 rows together = {_fmt(s.iloc[:3].sum())} "
                    f"({s.iloc[:3].sum() / total * 100:.1f}% of the result total)"
                )
    return facts
